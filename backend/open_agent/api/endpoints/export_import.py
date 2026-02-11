from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session
from ...db.database import get_db
from ...services.export_import_service import ExportImportService

router = APIRouter()

@router.get("/export/{agent_id}")
async def export_agent(agent_id: int, db: Session = Depends(get_db)):
    service = ExportImportService(db)
    try:
        data = service.export_agent_bundle(agent_id)
        return Response(
            content=data,
            media_type="application/zip",
            headers={
                "Content-Disposition": f"attachment; filename=agent_{agent_id}_export.zip"
            }
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/import")
async def import_agent(template_data: dict, db: Session = Depends(get_db)):
    service = ExportImportService(db)
    try:
        agent = service.import_from_template(template_data)
        return {"status": "success", "agent_id": agent.id if agent else None}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


