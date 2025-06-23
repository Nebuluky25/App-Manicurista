import os
from uuid import UUID
from typing import Optional, List
from datetime import date, time
from fastapi.concurrency import run_in_threadpool

from fastapi import FastAPI, Request, Form, status, Depends, Header, HTTPException
from fastapi.responses import RedirectResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from dotenv import load_dotenv
from supabase import create_client

# ───── Load env vars ──────────────────────────────────────────────────────────
load_dotenv()
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_SERVICE_ROLE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
SUPABASE_API_TOKEN = os.getenv("SUPABASE_API_TOKEN")

# ───── Initialize Supabase client ─────────────────────────────────────────────
supabase_client = create_client(SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY)

# ───── FastAPI Setup ──────────────────────────────────────────────────────────
app = FastAPI()
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# ───── API Key Protection ─────────────────────────────────────────────────────
async def verify_api_key(x_api_key: str = Header(...)):
    if x_api_key != SUPABASE_API_TOKEN:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid API Key")

# ───── Pydantic Models ────────────────────────────────────────────────────────
class CitaCreate(BaseModel):
    cliente_id: UUID
    fecha: date
    hora: time
    servicio: Optional[str] = None
    notas: Optional[str] = None
    recordatorio_enviado: Optional[bool] = False
    confirmada: Optional[bool] = False
    cancelada: Optional[bool] = False
    duracion: Optional[int] = None

class CitaUpdate(BaseModel):
    cliente_id: Optional[UUID] = None
    fecha: Optional[date] = None
    hora: Optional[time] = None
    servicio: Optional[str] = None
    notas: Optional[str] = None
    recordatorio_enviado: Optional[bool] = None
    confirmada: Optional[bool] = None
    cancelada: Optional[bool] = None
    duracion: Optional[int] = None

class CitaOut(BaseModel):
    id: UUID
    cliente_id: UUID
    cliente_nombre: str
    fecha: date
    hora: time
    servicio: Optional[str]
    notas: Optional[str]
    recordatorio_enviado: Optional[bool]
    confirmada: Optional[bool]
    cancelada: Optional[bool]
    duracion: Optional[int]

# ───── INDEX ───────────────────────────────────────────────────────────────────
@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse("base.html", {"request": request})

@app.get("/servicios", response_class=HTMLResponse)
async def servicios(request: Request):
    return templates.TemplateResponse("servicios.html", {"request": request})

# ───── CLIENTES ────────────────────────────────────────────────────────────────
@app.get("/clientes", response_class=HTMLResponse, name="clientes")
async def clientes(request: Request, nombre: str = '', apellidos: str = '', telefono: str = '', correo_electronico: str = ''):
    query = supabase_client.table("clientes").select("*")
    if nombre:
        query = query.ilike("nombre", f"%{nombre}%")
    if apellidos:
        query = query.ilike("apellidos", f"%{apellidos}%")
    if telefono:
        query = query.ilike("telefono", f"%{telefono}%")
    if correo_electronico:
        query = query.ilike("correo_electronico", f"%{correo_electronico}%")

    response = query.order("nombre").execute()
    return templates.TemplateResponse("clientes.html", {
        "request": request,
        "clientes": response.data or []
    })

@app.get("/clientes/nuevo", response_class=HTMLResponse)
async def nuevo_cliente_form(request: Request):
    return templates.TemplateResponse("cliente_form.html", {"request": request, "cliente": None})

@app.post("/clientes/nuevo")
async def nuevo_cliente(nombre: str = Form(...), apellidos: str = Form(...), telefono: str = Form(...), correo_electronico: str = Form(...)):
    result = supabase_client.table("clientes").insert({
        "nombre": nombre,
        "apellidos": apellidos,
        "telefono": telefono,
        "correo_electronico": correo_electronico
    }).execute()

    if result.error:
        return HTMLResponse(f"<h1>Error al crear cliente:</h1><p>{result.error.message}</p>", status_code=500)
    return RedirectResponse(url="/clientes", status_code=status.HTTP_303_SEE_OTHER)

@app.get("/clientes/editar/{id}", response_class=HTMLResponse)
async def editar_cliente_form(request: Request, id: UUID):
    response = supabase_client.table("clientes").select("*").eq("id", str(id)).single().execute()
    if not response.data:
        return HTMLResponse("<h1>Cliente no encontrado</h1>", status_code=404)
    return templates.TemplateResponse("cliente_form.html", {"request": request, "cliente": response.data})

@app.post("/clientes/editar/{id}")
async def editar_cliente(id: UUID, nombre: str = Form(...), apellidos: str = Form(...), telefono: str = Form(...), correo_electronico: str = Form(...)):
    result = supabase_client.table("clientes").update({
        "nombre": nombre,
        "apellidos": apellidos,
        "telefono": telefono,
        "correo_electronico": correo_electronico
    }).eq("id", str(id)).execute()

    if result.error:
        return HTMLResponse(f"<h1>Error al editar cliente:</h1><p>{result.error.message}</p>", status_code=500)
    return RedirectResponse(url="/clientes", status_code=status.HTTP_303_SEE_OTHER)

@app.post("/clientes/eliminar/{id}")
async def eliminar_cliente(id: UUID):
    result = supabase_client.table("clientes").delete().eq("id", str(id)).execute()
    if result.error:
        return HTMLResponse(f"<h1>Error al eliminar cliente:</h1><p>{result.error.message}</p>", status_code=500)
    return RedirectResponse(url="/clientes", status_code=status.HTTP_303_SEE_OTHER)

@app.get("/clientes/{id}", response_class=HTMLResponse)
async def cliente_detalle(request: Request, id: UUID):
    response = supabase_client.table("clientes").select("*").eq("id", str(id)).single().execute()
    if not response.data:
        return HTMLResponse("<h1>Cliente no encontrado</h1>", status_code=404)
    return templates.TemplateResponse("cliente_detalle.html", {"request": request, "cliente": response.data})


async def obtener_clientes() -> List[dict]:
    try:
        response = supabase_client.table("clientes").select("id,nombre,apellidos").order("nombre").execute()
        if response.error:
            print("❌ Error al obtener clientes:", response.error.message)
            return []
        return response.data or []
    except Exception as e:
        print("❌ Exception en obtener_clientes:", e)
        return []

# ───── CITAS (API) ─────────────────────────────────────────────────────────────
@app.get("/citas", response_class=HTMLResponse, name="citas")
async def citas(request: Request):
    clientes = await run_in_threadpool(obtener_clientes)
    api_key = SUPABASE_API_TOKEN
    hoy = date.today().isoformat()
    return templates.TemplateResponse("citas.html", {
        "request": request,
        "clientes": clientes,
        "api_key": api_key,
        "hoy": hoy
    })


@app.get("/api/citas", response_model=List[CitaOut], dependencies=[Depends(verify_api_key)])
async def get_citas():
    try:
        response = supabase_client.table("citas").select(
            """
            id,
            cliente_id,
            fecha,
            hora,
            servicio,
            notas,
            recordatorio_enviado,
            confirmada,
            cancelada,
            duracion,
            clientes (
                nombre,
                apellidos
            )
            """
        ).order("fecha").execute()

        if not response.data:
            return []

        citas = []
        for c in response.data:
            cliente = c.get("clientes", {})
            nombre_completo = f"{cliente.get('nombre', '')} {cliente.get('apellidos', '')}".strip()
            citas.append(CitaOut(
                id=c["id"],
                cliente_id=c["cliente_id"],
                cliente_nombre=nombre_completo,
                fecha=c["fecha"],
                hora=c["hora"],
                servicio=c.get("servicio"),
                notas=c.get("notas"),
                recordatorio_enviado=c.get("recordatorio_enviado"),
                confirmada=c.get("confirmada"),
                cancelada=c.get("cancelada"),
                duracion=c.get("duracion")
            ))
        return citas
    except Exception as e:
        print("❌ Error al obtener citas:", e)
        raise HTTPException(status_code=500, detail="No se pudieron obtener las citas")

@app.post("/api/citas", dependencies=[Depends(verify_api_key)])
async def crear_cita(cita: CitaCreate):
    cliente_check = supabase_client.table("clientes").select("id").eq("id", str(cita.cliente_id)).execute()
    if not cliente_check.data:
        return JSONResponse({"error": "Cliente no encontrado"}, status_code=404)

    result = supabase_client.table("citas").insert(cita.dict()).execute()
    if result.error:
        return JSONResponse({"error": "Error al crear cita"}, status_code=500)

    return JSONResponse({"message": "Cita creada con éxito"})

@app.put("/api/citas/{id}", dependencies=[Depends(verify_api_key)])
async def actualizar_cita(id: UUID, cita: CitaUpdate):
    result = supabase_client.table("citas").update(cita.dict(exclude_unset=True)).eq("id", str(id)).execute()
    if result.error:
        return JSONResponse({"error": "Error al actualizar cita"}, status_code=500)
    return JSONResponse({"message": "Cita actualizada correctamente"})

@app.delete("/api/citas/{id}", dependencies=[Depends(verify_api_key)])
async def eliminar_cita(id: UUID):
    result = supabase_client.table("citas").delete().eq("id", str(id)).execute()
    if result.error:
        return JSONResponse({"error": "Error al eliminar cita"}, status_code=500)
    return JSONResponse({"message": "Cita eliminada correctamente"})

# ───── RUN (for local dev) ─────────────────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=int(os.getenv("PORT", 8000)))
