import os
from uuid import UUID
from datetime import date
from fastapi import FastAPI, Request, Form, status, Depends, Header, HTTPException, Query
from fastapi.responses import RedirectResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from dotenv import load_dotenv
from supabase import create_client
from typing import Optional

load_dotenv()

# Variables de entorno necesarias
SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_SERVICE_ROLE_KEY = os.environ.get("SUPABASE_SERVICE_ROLE_KEY")  # Llave secreta con todos los permisos
SUPABASE_API_TOKEN = os.environ.get("SUPABASE_API_TOKEN")  # Para uso interno de tu app (API Key personalizada)

# Crear cliente de Supabase con permisos completos (backend)
supabase_client = create_client(SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY)


app = FastAPI()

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
    return templates.TemplateResponse("base.html", {"request": request})

@app.get("/servicios", response_class=HTMLResponse)
async def servicios(request: Request):
    return templates.TemplateResponse("servicios.html", {"request": request})

# --- CLIENTES ---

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
    clientes = response.data if response.data else []
    return templates.TemplateResponse("clientes.html", {"request": request, "clientes": clientes})

@app.get("/clientes/nuevo", response_class=HTMLResponse, name="nuevo_cliente_form")
async def nuevo_cliente_form(request: Request):
    return templates.TemplateResponse("cliente_form.html", {"request": request, "cliente": None})

@app.post("/clientes/nuevo", name="nuevo_cliente")
async def nuevo_cliente(
    nombre: str = Form(...),
    apellidos: str = Form(...),
    telefono: str = Form(...),
    correo_electronico: str = Form(...)
):
    result = supabase_client.table("clientes").insert({
        "nombre": nombre,
        "apellidos": apellidos,
        "telefono": telefono,
        "correo_electronico": correo_electronico
    }).execute()

    if result.error:
        return HTMLResponse(f"<h1>Error al crear cliente:</h1><p>{result.error.message}</p>", status_code=500)

    return RedirectResponse(url="/clientes", status_code=status.HTTP_303_SEE_OTHER)

@app.get("/clientes/editar/{id}", response_class=HTMLResponse, name="editar_cliente_form")
async def editar_cliente_form(request: Request, id: UUID):
    response = supabase_client.table("clientes").select("*").eq("id", str(id)).single().execute()
    if not response.data:
        return HTMLResponse("<h1>Cliente no encontrado</h1>", status_code=404)
    return templates.TemplateResponse("cliente_form.html", {"request": request, "cliente": response.data})

@app.post("/clientes/editar/{id}", name="editar_cliente")
async def editar_cliente(
    id: UUID,
    nombre: str = Form(...),
    apellidos: str = Form(...),
    telefono: str = Form(...),
    correo_electronico: str = Form(...)
):
    result = supabase_client.table("clientes").update({
        "nombre": nombre,
        "apellidos": apellidos,
        "telefono": telefono,
        "correo_electronico": correo_electronico
    }).eq("id", str(id)).execute()

    if result.error:
        return HTMLResponse(f"<h1>Error al editar cliente:</h1><p>{result.error.message}</p>", status_code=500)

    return RedirectResponse(url="/clientes", status_code=status.HTTP_303_SEE_OTHER)

@app.post("/clientes/eliminar/{id}", name="eliminar_cliente")
async def eliminar_cliente(id: UUID):
    result = supabase_client.table("clientes").delete().eq("id", str(id)).execute()

    if result.error:
        return HTMLResponse(f"<h1>Error al eliminar cliente:</h1><p>{result.error.message}</p>", status_code=500)

    return RedirectResponse(url="/clientes", status_code=status.HTTP_303_SEE_OTHER)

@app.get("/clientes/{id}", response_class=HTMLResponse, name="cliente_detalle")
async def cliente_detalle(request: Request, id: UUID):
    response = supabase_client.table("clientes").select("*").eq("id", str(id)).single().execute()
    if not response.data:
        return HTMLResponse("<h1>Cliente no encontrado</h1>", status_code=404)
    return templates.TemplateResponse("cliente_detalle.html", {"request": request, "cliente": response.data})

# --- CITAS ---

# Ruta para mostrar la página de citas con clientes y API key para JS
@app.get("/citas", response_class=HTMLResponse)
async def citas(request: Request):
    try:
        clientes_resp = supabase_client.table("clientes").select("id, nombre, apellidos").order("nombre").execute()
        clientes = clientes_resp.data or []
    except Exception as e:
        print("❌ Error al cargar clientes para citas:", e)
        return HTMLResponse("<h1>Error al cargar página de citas</h1>", status_code=500)

    return templates.TemplateResponse("citas.html", {
        "request": request,
        "clientes": clientes,
        "api_key": SUPABASE_API_TOKEN,
        "hoy": date.today().isoformat()
    })
    
# API para obtener citas (protegida por API key)
@app.get("/api/citas", dependencies=[Depends(verify_api_key)])
async def get_citas():
    try:
        response = supabase_client.table("citas").select("id, cliente_id, fecha, hora, servicio, notas").execute()
        citas = response.data or []
        return JSONResponse(content=citas)
    except Exception as e:
        print("❌ Error al obtener citas:", e)
        return JSONResponse({"error": "No se pudieron obtener las citas"}, status_code=500)

# Crear una cita nueva
@app.post("/api/citas", dependencies=[Depends(verify_api_key)])
async def crear_cita(
    cliente_id: UUID,
    fecha: str,
    hora: str,
    servicio: Optional[str] = None,
    notas: Optional[str] = None
):
    cliente_check = supabase_client.table("clientes").select("id").eq("id", str(cliente_id)).execute()
    if not cliente_check.data:
        return JSONResponse({"error": "Cliente no encontrado"}, status_code=404)

    result = supabase_client.table("citas").insert({
        "cliente_id": str(cliente_id),
        "fecha": fecha,
        "hora": hora,
        "servicio": servicio,
        "notas": notas
    }).execute()

    if result.error:
        return JSONResponse({"error": "Error al crear cita"}, status_code=500)

    return JSONResponse({"message": "Cita creada con éxito"})

# Actualizar cita
@app.put("/api/citas/{id}", dependencies=[Depends(verify_api_key)])
async def actualizar_cita(
    id: UUID,
    cliente_id: UUID,
    fecha: str,
    hora: str,
    servicio: Optional[str] = None,
    notas: Optional[str] = None
):
    result = supabase_client.table("citas").update({
        "cliente_id": str(cliente_id),
        "fecha": fecha,
        "hora": hora,
        "servicio": servicio,
        "notas": notas
    }).eq("id", str(id)).execute()

    if result.error:
        return JSONResponse({"error": "Error al actualizar cita"}, status_code=500)

    return JSONResponse({"message": "Cita actualizada correctamente"})

# Eliminar cita
@app.delete("/api/citas/{id}", dependencies=[Depends(verify_api_key)])
async def eliminar_cita(id: UUID):
    result = supabase_client.table("citas").delete().eq("id", str(id)).execute()
    if result.error:
        return JSONResponse({"error": "Error al eliminar cita"}, status_code=500)
    return JSONResponse({"message": "Cita eliminada correctamente"})

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))