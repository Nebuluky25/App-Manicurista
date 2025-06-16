import os
from fastapi import FastAPI, Request, Form, status, Depends, Header, HTTPException
from fastapi.responses import RedirectResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from uuid import UUID
from dotenv import load_dotenv
from supabase import create_client, Client
import supabase
load_dotenv()

# Variables de entorno necesarias
SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY")
SUPABASE_API_TOKEN = os.environ.get("SUPABASE_API_TOKEN")  # Para uso interno de tu app (API Key personalizada)

# Crear cliente de Supabase
supabase_client = create_client(SUPABASE_URL, SUPABASE_KEY)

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
    try:
        return templates.TemplateResponse("index.html", {"request": request})
    except Exception as e:
        return HTMLResponse(f"<h1>Error</h1><p>{e}</p>", status_code=500)

@app.get("/servicios", response_class=HTMLResponse)
async def servicios(request: Request):
    return templates.TemplateResponse("servicios.html", {"request": request})

# ---------- CLIENTES ----------
@app.get("/clientes", response_class=HTMLResponse)
async def clientes(request: Request):
    response = supabase.table("clientes").select("*").order("nombre", desc=False).execute()
    return templates.TemplateResponse("clientes.html", {"request": request, "clientes": response.data})

@app.get("/clientes/nuevo", response_class=HTMLResponse)
async def nuevo_cliente_form(request: Request):
    return templates.TemplateResponse("cliente_form.html", {"request": request, "cliente": None})

@app.post("/clientes/nuevo", dependencies=[Depends(verify_api_key)])
async def nuevo_cliente(nombre: str = Form(...), apellidos: str = Form(...), telefono: str = Form(...), correo_electronico: str = Form(...)):
    supabase.table("clientes").insert({
        "nombre": nombre,
        "apellidos": apellidos,
        "telefono": telefono,
        "correo_electronico": correo_electronico
    }).execute()
    return RedirectResponse(url="/clientes", status_code=status.HTTP_303_SEE_OTHER)

@app.get("/clientes/editar/{id}", response_class=HTMLResponse)
async def editar_cliente_form(request: Request, id: UUID):
    response = supabase.table("clientes").select("*").eq("id", str(id)).single().execute()
    return templates.TemplateResponse("cliente_form.html", {"request": request, "cliente": response.data})

@app.post("/clientes/editar/{id}", dependencies=[Depends(verify_api_key)])
async def editar_cliente(id: UUID, nombre: str = Form(...), apellidos: str = Form(...), telefono: str = Form(...), correo_electronico: str = Form(...)):
    supabase.table("clientes").update({
        "nombre": nombre,
        "apellidos": apellidos,
        "telefono": telefono,
        "correo_electronico": correo_electronico
    }).eq("id", str(id)).execute()
    return RedirectResponse(url="/clientes", status_code=status.HTTP_303_SEE_OTHER)

@app.post("/clientes/eliminar/{id}", dependencies=[Depends(verify_api_key)])
async def eliminar_cliente(id: UUID):
    supabase.table("clientes").delete().eq("id", str(id)).execute()
    return RedirectResponse(url="/clientes", status_code=status.HTTP_303_SEE_OTHER)

# ---------- CITAS ----------
@app.get("/citas", response_class=HTMLResponse)
async def citas(request: Request):
    return templates.TemplateResponse("citas.html", {"request": request})

@app.get("/citas/nueva", response_class=HTMLResponse)
async def nueva_cita_form(request: Request, fecha: str = '', hora: str = ''):
    response = supabase.table("clientes").select("id, nombre, apellidos").order("nombre").execute()
    return templates.TemplateResponse("cita_form.html", {"request": request, "clientes": response.data, "fecha": fecha, "hora": hora})

@app.post("/citas/nueva", dependencies=[Depends(verify_api_key)])
async def nueva_cita(cliente_id: UUID = Form(...), fecha: str = Form(...), hora: str = Form(...), notas: str = Form(None), servicio: str = Form(None)):
    supabase.table("citas").insert({
        "cliente_id": str(cliente_id),
        "fecha": fecha,
        "hora": hora,
        "notas": notas,
        "servicio": servicio
    }).execute()
    return RedirectResponse(url="/citas", status_code=status.HTTP_303_SEE_OTHER)

@app.get("/citas/editar/{id}", response_class=HTMLResponse)
async def editar_cita_form(request: Request, id: UUID):
    cita = supabase.table("citas").select("*").eq("id", str(id)).single().execute()
    clientes = supabase.table("clientes").select("id, nombre, apellidos").execute()
    return templates.TemplateResponse("cita_form.html", {"request": request, "cita": cita.data, "clientes": clientes.data})

@app.post("/citas/editar/{id}", dependencies=[Depends(verify_api_key)])
async def editar_cita(id: UUID, cliente_id: UUID = Form(...), fecha: str = Form(...), hora: str = Form(...), notas: str = Form(None), servicio: str = Form(None)):
    supabase.table("citas").update({
        "cliente_id": str(cliente_id),
        "fecha": fecha,
        "hora": hora,
        "notas": notas,
        "servicio": servicio
    }).eq("id", str(id)).execute()
    return RedirectResponse(url="/citas", status_code=status.HTTP_303_SEE_OTHER)

@app.post("/citas/cancelar/{id}", dependencies=[Depends(verify_api_key)])
async def cancelar_cita(id: UUID):
    supabase.table("citas").delete().eq("id", str(id)).execute()
    return RedirectResponse(url="/citas", status_code=status.HTTP_303_SEE_OTHER)

@app.get("/api/citas", dependencies=[Depends(verify_api_key)])
async def api_citas():
    response = supabase.table("citas").select("id, fecha, hora, servicio").execute()
    eventos = []
    for row in response.data:
        eventos.append({
            "id": row["id"],
            "title": row["servicio"] or "Cita",
            "start": f"{row['fecha']}T{row['hora']}"
        })
    return eventos

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))