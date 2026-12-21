from brain.i18n import t
from brain.modules.insights import Insights
from brain.tools.decorators import tool

insights = Insights()


@tool(
    description=(
        "Give the proactive suggestions BRAIN has worked out by itself from how the household uses it, for now "
        "based on recurring shopping patterns (products bought at a steady pace that look due again, even if "
        "nobody said they ran out). Use it for 'any suggestions?', 'do you notice anything?' or similar."
    ),
    category="shopping",
)
def get_suggestions():
    """Proactive suggestions learned from usage patterns."""

    items = insights.recurring_shopping()

    if not items:
        return {"suggestions": [], "message": t("I have no suggestions for now.")}

    return {"suggestions": items}
