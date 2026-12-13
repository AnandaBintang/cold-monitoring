from datetime import datetime, timezone
from typing import Annotated

from pydantic import PlainSerializer

# Respons selalu UTC (`...Z`), apa pun zona waktu sesi database.
UtcDatetime = Annotated[
    datetime, PlainSerializer(lambda d: d.astimezone(timezone.utc), return_type=datetime)]
