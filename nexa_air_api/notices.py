"""Service notices (added in Lesson 11.1): the station notices Nexa Air's agents read through the OpenAPI tool. Read
only, from the generated Datasets/documents/api/service_notices.json, unchanged.

Off by default, so the API description Module 5 reads stays as it was: `python -m nexa_air_api --with notices`.
"""
import json
import os
from pathlib import Path

from fastapi import HTTPException, Query
from fastapi import Path as PathParam

NOTICES = Path(os.environ.get("NEXA_NOTICES", "Datasets/documents/api/service_notices.json"))


def add_notices(app, path=NOTICES):
    notices = {n["notice_id"]: n for n in json.loads(Path(path).read_text(encoding="utf-8"))}

    @app.get("/notices", operation_id="list_service_notices", summary="The service notices for one Nexa Air station")
    def list_notices(station: str = Query(description="The station's city, for example Orlando")):
        return {"station": station,
                "notices": [n for n in notices.values() if n["station"].lower() == station.lower()]}

    @app.get("/notices/{notice_id}", operation_id="get_service_notice", summary="One service notice, by its id")
    def get_notice(notice_id: str = PathParam(description="The notice id, for example SN-01")):
        if notice_id not in notices:
            raise HTTPException(404, "no such notice")
        return notices[notice_id]

    return app
