from datetime import timedelta
from statistics import mean, pstdev

from app.models.tables import Anomaly, Notification
from app.repositories.demo import usage
from app.utils.time import IST, now, utc


def assess(db, apt, models, settings, loss=0, consumption=False):
    rows = usage(db, apt, 25)
    typical = apt.hourly_litres * apt.residents / 200
    amount = rows[-1].usage_litres if consumption else max(0, loss)
    previous = rows[-2].usage_litres if len(rows) >= 2 else typical
    # Simulated consumption is stamped at the end of the interval.
    interval = timedelta(hours=1)
    hour = utc(apt.simulated_at - interval if consumption else apt.simulated_at).astimezone(IST).hour
    score = 0.0
    reasons = []
    high = False
    if consumption or amount:
        forest = models["anomaly"]
        sample = [[hour, amount, amount - previous]]
        score = float(-forest.score_samples(sample)[0])
        if score > -forest.offset_:
            reasons.append("Unexpected consumption pattern")
    if loss >= settings.loss_litres:
        reasons.append("Sudden water loss since the previous reading")
        high = True
    if consumption:
        if amount >= typical * settings.spike_factor:
            reasons.append("Abnormal demand spike")
            high = True
        past = [r.usage_litres for r in rows[:-1]]
        if len(past) >= 6 and amount > mean(past) + settings.sigma * max(pstdev(past), 50):
            reasons.append("Usage above the recent statistical threshold")
        if len(rows) >= 3 and all(
            utc(r.simulated_at - interval).astimezone(IST).hour < 6
            and r.usage_litres >= settings.night_litres
            for r in rows[-3:]
        ):
            reasons.append("Continuous overnight usage")
        if apt.scenario == "leakage" or amount >= typical * 1.8:
            reasons.append("Possible leakage or unusually high usage")
    if not apt.tank.device.online:
        reasons.append("Sensor offline")
        high = True
    severity = ("high" if high else "medium") if reasons else "none"
    explanation = ". ".join(reasons) if reasons else "No threshold or model alert"
    action = (
        "Verify the sensor and inspect supply lines with maintenance."
        if reasons
        else "Continue monitoring."
    )
    timestamp = now()
    if reasons:
        db.add(
            Anomaly(
                apartment_id=apt.id,
                score=score,
                severity=severity,
                explanation=explanation,
                recommended_action=action,
                created_at=timestamp,
            )
        )
        db.add(Notification(apartment_id=apt.id, message=explanation))
    return {
        "anomaly": bool(reasons),
        "score": score,
        "severity": severity,
        "explanation": explanation,
        "recommended_action": action,
        "created_at": utc(timestamp),
    }
