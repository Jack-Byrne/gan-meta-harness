def calculate_average(numbers):
    if not numbers:
        return None
    total = 0
    for num in numbers:
        total += num
    return total / len(numbers)


def get_user_name(user):
    if not user or "name" not in user or not user["name"]:
        return None
    return user["name"]