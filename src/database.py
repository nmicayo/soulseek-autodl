from datetime import datetime
from peewee import (
    SqliteDatabase,
    Model,
    IntegerField,
    CharField,
    FloatField,
    DateTimeField,
    BooleanField,
)

db = SqliteDatabase("autodl.db")


class BaseModel(Model):
    class Meta:
        database = db


class WantedRelease(BaseModel):
    discogs_id = IntegerField(unique=True)
    artist = CharField()
    title = CharField()
    year = IntegerField(null=True)
    formats = CharField(null=True)       # JSON serializado: '["Vinyl", "LP"]'
    genres = CharField(null=True)
    notes = CharField(null=True)

    # estado do download
    status = CharField(default="pending")   # pending | searching | found | downloading | done | failed | skipped
    retries = IntegerField(default=0)
    last_tried = DateTimeField(null=True)
    matched_files = CharField(null=True)   # JSON com os filenames baixados
    score = FloatField(null=True)

    added_at = DateTimeField(default=datetime.now)
    updated_at = DateTimeField(default=datetime.now)

    class Meta:
        table_name = "wanted_releases"

    def save(self, *args, **kwargs):
        self.updated_at = datetime.now()
        return super().save(*args, **kwargs)


def init():
    db.connect(reuse_if_open=True)
    db.create_tables([WantedRelease], safe=True)


def close():
    if not db.is_closed():
        db.close()
