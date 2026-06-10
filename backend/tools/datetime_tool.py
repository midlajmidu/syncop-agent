from datetime import datetime
from zoneinfo import ZoneInfo


def get_current_datetime():

    now = datetime.now(
        ZoneInfo(
            "Asia/Kolkata"
        )
    )

    return {
        "date":
        now.strftime(
            "%Y-%m-%d"
        ),

        "day":
        now.strftime(  
            "%A"
        ),

        "time":
        now.strftime(
            "%I:%M %p"
        )
    }