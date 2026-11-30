"""agregar columnas faltantes

Revision ID: 0002_agregar_columnas_faltantes
Revises: 0001_sqlite_initial
Create Date: 2026-11-30

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0002_agregar_columnas_faltantes"
down_revision: Union[str, Sequence[str], None] = "0001_sqlite_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Agrega la columna categoria en productos (y su índice) si no existe."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columnas_productos = {col["name"] for col in inspector.get_columns("productos")}

    if "categoria" not in columnas_productos:
        op.add_column(
            "productos",
            sa.Column("categoria", sa.String(length=100), nullable=True),
        )

    indices_productos = {idx["name"] for idx in inspector.get_indexes("productos")}
    nombre_indice = op.f("ix_productos_categoria")
    if nombre_indice not in indices_productos:
        op.create_index(nombre_indice, "productos", ["categoria"], unique=False)


def downgrade() -> None:
    """Elimina el índice y la columna categoria de productos si existen."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    indices_productos = {idx["name"] for idx in inspector.get_indexes("productos")}
    nombre_indice = op.f("ix_productos_categoria")
    if nombre_indice in indices_productos:
        op.drop_index(nombre_indice, table_name="productos")

    columnas_productos = {col["name"] for col in inspector.get_columns("productos")}
    if "categoria" in columnas_productos:
        op.drop_column("productos", "categoria")
