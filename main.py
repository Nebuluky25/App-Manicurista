import os
from uuid import UUID, uuid4
import logging

from fastapi import (
    FastAPI,
    Request,
    Form,
    HTTPException,
    status,
    Header,
    Depends,
    Request
)
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from pydantic import BaseModel, Field
from typing import Optional, List

from dotenv import load_dotenv
from supabase import create_client
load_dotenv()

# Variables de entorno necesarias
SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_SERVICE_ROLE_KEY = os.environ.get("SUPABASE_SERVICE_ROLE_KEY")  # Llave secreta con todos los permisos
SUPABASE_API_TOKEN = os.environ.get("SUPABASE_API_TOKEN")  # Para uso interno de tu app (API Key personalizada)

# Crear cliente de Supabase con permisos completos (backend)
supabase_client = create_client(SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY)


app = FastAPI()

# Pydantic models para las citas

class Cita(BaseModel):
    id: UUID
    cliente_id: UUID
    fecha: str  # Use str for date, convert if needed
    hora: str   # Use str for time, convert if needed
    notas: Optional[str] = None
    servicio: Optional[str] = None
    recordatorio_enviado: Optional[bool] = False
    confirmada: Optional[bool] = False
    cancelada: Optional[bool] = False

class CitaCreate(BaseModel):
    cliente_id: UUID
    fecha: str
    hora: str
    notas: Optional[str] = None
    servicio: Optional[str] = None

class CitaUpdate(BaseModel):
    fecha: Optional[str] = None
    hora: Optional[str] = None
    notas: Optional[str] = None
    servicio: Optional[str] = None
    recordatorio_enviado: Optional[bool] = None
    confirmada: Optional[bool] = None
    cancelada: Optional[bool] = None

# Static and templates setup
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# ---------- API KEY VERIFICATION ----------
async def verify_api_key(x_api_key: str = Header(...)):
    if x_api_key != SUPABASE_API_TOKEN:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid API Key")

# ---------- INDEX ----------
@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    try:
        return templates.TemplateResponse("base.html", {"request": request})
    except Exception as e:
        return HTMLResponse(f"<h1>Error</h1><p>{e}</p>", status_code=500)

@app.get("/servicios", response_class=HTMLResponse)
async def servicios(request: Request):
    return templates.TemplateResponse("servicios.html", {"request": request})

# ---------- CLIENTES ----------

@app.get("/clientes", response_class=HTMLResponse, name="clientes")
async def clientes(
    request: Request,
    nombre: str = '',
    apellidos: str = '',
    telefono: str = '',
    correo_electronico: str = ''
):
    # Construye la consulta base y aplica filtros si se pasan
    query = supabase_client.table("clientes").select("*")
    if nombre:
        query = query.ilike("nombre", f"%{nombre}%")
    if apellidos:
        query = query.ilike("apellidos", f"%{apellidos}%")
    if telefono:
        query = query.ilike("telefono", f"%{telefono}%")
    if correo_electronico:
        query = query.ilike("correo_electronico", f"%{correo_electronico}%")

    # Ejecuta y renderiza
    response = query.order("nombre").execute()
    return templates.TemplateResponse("clientes.html", {
        "request": request,
        "clientes": response.data or []
    })



# Mostrar formulario para nuevo cliente (sin UUID)
@app.get("/clientes/nuevo", response_class=HTMLResponse, name="nuevo_cliente_form")
async def nuevo_cliente_form(request: Request):
    return templates.TemplateResponse("cliente_form.html", {"request": request, "cliente": None})

# Procesar formulario para crear nuevo cliente
@app.post("/clientes/nuevo",name="nuevo_cliente")
async def nuevo_cliente(
    nombre: str = Form(...),
    apellidos: str = Form(...),
    telefono: str = Form(...),
    correo_electronico: str = Form(...)
):
    supabase_client.table("clientes").insert({
        "nombre": nombre,
        "apellidos": apellidos,
        "telefono": telefono,
        "correo_electronico": correo_electronico
    }).execute()
    return RedirectResponse(url="/clientes", status_code=status.HTTP_303_SEE_OTHER)

# Mostrar formulario para editar cliente (con UUID)
@app.get("/clientes/editar/{id}", response_class=HTMLResponse, name="editar_cliente_form")
async def editar_cliente_form(request: Request, id: UUID):
    response = supabase_client.table("clientes").select("*").eq("id", str(id)).single().execute()
    if not response.data:
        return HTMLResponse("<h1>Cliente no encontrado</h1>", status_code=404)
    return templates.TemplateResponse("cliente_form.html", {
        "request": request,
        "cliente": response.data
    })

# Procesar edición de cliente
@app.post("/clientes/editar/{id}", name="editar_cliente")
async def editar_cliente(
    id: UUID,
    nombre: str = Form(...),
    apellidos: str = Form(...),
    telefono: str = Form(...),
    correo_electronico: str = Form(...)
):
    supabase_client.table("clientes").update({
        "nombre": nombre,
        "apellidos": apellidos,
        "telefono": telefono,
        "correo_electronico": correo_electronico
    }).eq("id", str(id)).execute()
    return RedirectResponse(url="/clientes", status_code=status.HTTP_303_SEE_OTHER)

# Eliminar cliente
@app.post("/clientes/eliminar/{id}", name="eliminar_cliente")
async def eliminar_cliente(id: UUID):
    supabase_client.table("clientes").delete().eq("id", str(id)).execute()
    return RedirectResponse(url="/clientes", status_code=status.HTTP_303_SEE_OTHER)

# Mostrar detalle del cliente (con UUID)
@app.get("/clientes/{id}", response_class=HTMLResponse, name="cliente_detalle")
async def cliente_detalle(request: Request, id: UUID):
    response = supabase_client.table("clientes").select("*").eq("id", str(id)).single().execute()
    if not response.data:
        return HTMLResponse("<h1>Cliente no encontrado</h1>", status_code=404)
    return templates.TemplateResponse("cliente_detalle.html", {
        "request": request,
        "cliente": response.data
    })

# ---------- API CITAS (REST con pydantic + API KEY) ----------
@app.get("/citas", response_class=HTMLResponse, name="citas")
async def citas(request: Request):
    try:
        response_clientes = supabase_client.table("clientes").select("*").execute()
        # Convierte a dict para acceder sin errores
        resp_dict = response_clientes.dict() if hasattr(response_clientes, 'dict') else {}
        if resp_dict.get("status_code") != 200 or resp_dict.get("data") is None:
            raise HTTPException(status_code=500, detail="Error al obtener clientes")
        clientes = resp_dict.get("data")
        api_key = SUPABASE_API_TOKEN or "DEFAULT_API_KEY"
        return templates.TemplateResponse("citas.html", {
            "request": request,
            "clientes": clientes,
            "api_key": api_key
        })
    except Exception as e:
        import traceback
        traceback_str = ''.join(traceback.format_exception(None, e, e.__traceback__))
        return HTMLResponse(f"<h1>Error en /citas</h1><pre>{traceback_str}</pre>", status_code=500)


@app.post("/api/citas", response_model=Cita, dependencies=[Depends(verify_api_key)], name="api_citas")
async def crear_cita(cita: CitaCreate):
    data = cita.dict()
    response = supabase_client.table("citas").insert(data).execute()
    resp_dict = response.dict() if hasattr(response, 'dict') else {}
    if resp_dict.get("status_code") != 201 or resp_dict.get("data") is None:
        raise HTTPException(status_code=500, detail="Error al crear cita")
    return resp_dict.get("data")[0]


@app.put("/api/citas/{cita_id}", response_model=Cita, dependencies=[Depends(verify_api_key)], name="api_actualizar_cita")
async def actualizar_cita(cita_id: UUID, cita: CitaUpdate):
    resp_check = supabase_client.table("citas").select("*").eq("id", str(cita_id)).execute()
    resp_check_dict = resp_check.dict() if hasattr(resp_check, 'dict') else {}
    if resp_check_dict.get("error") is not None or len(resp_check_dict.get("data", [])) == 0:
        raise HTTPException(status_code=404, detail="Cita no encontrada")

    response = supabase_client.table("citas").update(cita.dict(exclude_unset=True)).eq("id", str(cita_id)).execute()
    resp_dict = response.dict() if hasattr(response, 'dict') else {}
    if resp_dict.get("error") is not None:
        raise HTTPException(status_code=500, detail="Error al actualizar cita")
    return resp_dict.get("data")[0]


@app.delete("/api/citas/{cita_id}", status_code=204, dependencies=[Depends(verify_api_key)], name="api_eliminar_cita")
async def eliminar_cita(cita_id: UUID):
    resp_check = supabase_client.table("citas").select("*").eq("id", str(cita_id)).execute()
    resp_check_dict = resp_check.dict() if hasattr(resp_check, 'dict') else {}
    if resp_check_dict.get("error") is not None or len(resp_check_dict.get("data", [])) == 0:
        raise HTTPException(status_code=404, detail="Cita no encontrada")

    response = supabase_client.table("citas").delete().eq("id", str(cita_id)).execute()
    resp_dict = response.dict() if hasattr(response, 'dict') else {}
    if resp_dict.get("error") is not None:
        raise HTTPException(status_code=500, detail="Error al eliminar cita")

    return  # 204 No Content

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))