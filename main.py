from fastapi import FastAPI, HTTPException, Depends, Header, status, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from typing import List, Optional
from uuid import UUID
from supabase import create_client, Client
import os

# Variables de entorno (configura las tuyas)
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")
API_KEY = os.getenv("API_KEY")

# Cliente Supabase
supabase_client: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

app = FastAPI()

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Ajustar para producción
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

templates = Jinja2Templates(directory="templates")

# ----- Pydantic models para citas -----
class CitaBase(BaseModel):
    cliente_id: UUID
    fecha: str  # YYYY-MM-DD
    hora: str   # HH:MM 24h
    servicio: Optional[str] = None
    notas: Optional[str] = None

class CitaCreate(CitaBase):
    pass

class CitaUpdate(CitaBase):
    pass

class Cita(CitaBase):
    id: UUID

# ----- Dependencia API Key -----
def validar_api_key(x_api_key: str = Header(...)):
    if x_api_key != API_KEY:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="API Key inválida")

# ----- RUTAS FRONTEND -----

@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    try:
        return templates.TemplateResponse("base.html", {"request": request})
    except Exception as e:
        return HTMLResponse(f"<h1>Error</h1><p>{e}</p>", status_code=500)

@app.get("/servicios", response_class=HTMLResponse)
async def servicios(request: Request):
    return templates.TemplateResponse("servicios.html", {"request": request})

# ---------- CLIENTES (tu código original, sin pydantic) ----------

@app.get("/clientes", response_class=HTMLResponse, name="clientes")
async def clientes(
    request: Request,
    nombre: str = '',
    apellidos: str = '',
    telefono: str = '',
    correo_electronico: str = ''
):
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

@app.get("/clientes/nuevo", response_class=HTMLResponse, name="nuevo_cliente_form")
async def nuevo_cliente_form(request: Request):
    return templates.TemplateResponse("cliente_form.html", {"request": request, "cliente": None})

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

@app.get("/clientes/editar/{id}", response_class=HTMLResponse, name="editar_cliente_form")
async def editar_cliente_form(request: Request, id: UUID):
    response = supabase_client.table("clientes").select("*").eq("id", str(id)).single().execute()
    if not response.data:
        return HTMLResponse("<h1>Cliente no encontrado</h1>", status_code=404)
    return templates.TemplateResponse("cliente_form.html", {
        "request": request,
        "cliente": response.data
    })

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

@app.post("/clientes/eliminar/{id}", name="eliminar_cliente")
async def eliminar_cliente(id: UUID):
    supabase_client.table("clientes").delete().eq("id", str(id)).execute()
    return RedirectResponse(url="/clientes", status_code=status.HTTP_303_SEE_OTHER)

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

@app.get("/api/citas", response_model=List[Cita], dependencies=[Depends(validar_api_key)])
def listar_citas():
    response = supabase_client.table("citas").select("*").execute()
    if response.status_code != 200:
        raise HTTPException(status_code=500, detail="Error al obtener citas")
    return response.data

@app.post("/api/citas", response_model=Cita, status_code=201, dependencies=[Depends(validar_api_key)])
def crear_cita(cita: CitaCreate):
    data = cita.dict()
    response = supabase_client.table("citas").insert(data).execute()
    if response.status_code != 201:
        raise HTTPException(status_code=500, detail="Error al crear cita")
    return response.data[0]

@app.put("/api/citas/{cita_id}", response_model=Cita, dependencies=[Depends(validar_api_key)])
def actualizar_cita(cita_id: UUID, cita: CitaUpdate):
    resp_check = supabase_client.table("citas").select("*").eq("id", str(cita_id)).execute()
    if resp_check.status_code != 200 or len(resp_check.data) == 0:
        raise HTTPException(status_code=404, detail="Cita no encontrada")
    response = supabase_client.table("citas").update(cita.dict()).eq("id", str(cita_id)).execute()
    if response.status_code != 200:
        raise HTTPException(status_code=500, detail="Error al actualizar cita")
    return response.data[0]

@app.delete("/api/citas/{cita_id}", status_code=204, dependencies=[Depends(validar_api_key)])
def eliminar_cita(cita_id: UUID):
    resp_check = supabase_client.table("citas").select("*").eq("id", str(cita_id)).execute()
    if resp_check.status_code != 200 or len(resp_check.data) == 0:
        raise HTTPException(status_code=404, detail="Cita no encontrada")
    response = supabase_client.table("citas").delete().eq("id", str(cita_id)).execute()
    if response.status_code not in (200, 204):
        raise HTTPException(status_code=500, detail="Error al eliminar cita")
    return

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))