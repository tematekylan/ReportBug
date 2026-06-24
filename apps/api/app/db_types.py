import uuid

from sqlalchemy import JSON, Uuid
from sqlalchemy.orm import mapped_column

PkUuid = lambda: mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
FkUuid = lambda **kw: mapped_column(Uuid(as_uuid=True), **kw)
JsonCol = JSON
