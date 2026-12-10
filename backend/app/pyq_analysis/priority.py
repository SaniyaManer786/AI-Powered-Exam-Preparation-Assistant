from ..config import Settings, get_settings


def classify_priority(frequency: float, settings: Settings | None = None) -> str:
    config = settings or get_settings()
    if frequency >= config.priority_high_min:
        return 'High'
    if frequency >= config.priority_medium_min:
        return 'Medium'
    if frequency > config.priority_low_min:
        return 'Low'
    return 'Not Found'
