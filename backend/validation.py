def validate_measurement(data):
    errors = []

    # Temperature
    if not -50 <= data["temperature"] <= 60:
        errors.append("Temperature is outside the valid range.")

    # Humidity
    if not 0 <= data["humidity"] <= 100:
        errors.append("Humidity must be between 0 and 100.")

    # Latitude
    if not -90 <= data["latitude"] <= 90:
        errors.append("Latitude must be between -90 and 90.")

    # Longitude
    if not -180 <= data["longitude"] <= 180:
        errors.append("Longitude must be between -180 and 180.")

    # Device ID
    if not data["device_id"].strip():
        errors.append("Device ID cannot be empty.")

    return errors