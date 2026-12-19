"""Template tags for Task Monitor."""

import random
import string

from django import template

register = template.Library()


@register.simple_tag
def random_id(size=8) -> str:
    """Generate random id."""
    chars = string.ascii_letters + string.digits
    return "id-" + "".join(random.choices(chars, k=size))  # noqa: S311
