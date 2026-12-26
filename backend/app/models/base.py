"""Shared model settings.

The tables are created by the SQL in alembic/versions, not from these classes. CHECK and
exclusion constraints live only there; the models mirror columns, keys and indexes.
"""

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Identity, Integer, MetaData, Text, func
from sqlalchemy.orm import DeclarativeBase, mapped_column

# PostgreSQL's own default names, so the models agree with docs/schema.sql.
NAMING_CONVENTION = {
    "pk": "%(table_name)s_pkey",
    "uq": "%(table_name)s_%(column_0_N_name)s_key",
    "fk": "%(table_name)s_%(column_0_name)s_fkey",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)
    type_annotation_map = {datetime: DateTime(timezone=True), str: Text, int: Integer}


def identity_pk():
    return mapped_column(BigInteger, Identity(always=True), primary_key=True)


def now_column():
    return mapped_column(DateTime(timezone=True), server_default=func.now())
