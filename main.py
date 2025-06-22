import os
from uuid import UUID
from datetime import datetime
from fastapi import FastAPI, Request, Form, status, Depends, Header, HTTPException, Query
from fastapi.responses import RedirectResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from dotenv import load_dotenv
from supabase import create_client
from typing import Optional

load_dotenv()

SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_SERVICE_ROLE_KEY = os.environ.get("SUPABASE_SERVICE_ROLE_KEY")
SUPABASE_API_TOKEN = os.environ.get("SUPABASE_API_TOKEN")

supabase_client = create_client(SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY)

app = FastAPI()

app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

async def verify_api_key(x_api_key: str = Header(...)):
    if x_api_key != SUPABASE_API_TOKEN:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid API Key")

def validar_fecha_hora(fecha: str, hora: str) -> bool:
    try:
        datetime.strptime(fecha, '%Y-%m-%d')
        datetime.strptime(hora, '%H:%M')
        return True
    except ValueError:
        return False

@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    try:
        return templates.TemplateResponse("base.html", {"request": request})
    except Exception as e:
        return HTMLResponse(f"<h1>Error</h1><p>{e}</p>", status_code=500)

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
        return HTMLResponse(f"<h1>Error creando cliente:</h1><p>{result.error.message}</p>", status_code=500)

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
    result = supabase_client.table("clientes").update({
        "nombre": nombre,
        "apellidos": apellidos,
        "telefono": telefono,
        "correo_electronico": correo_electronico
    }).eq("id", str(id)).execute()

    if result.error:
        return HTMLResponse(f"<h1>Error editando cliente:</h1><p>{result.error.message}</p>", status_code=500)

    return RedirectResponse(url="/clientes", status_code=status.HTTP_303_SEE_OTHER)

@app.post("/clientes/eliminar/{id}", name="eliminar_cliente")
async def eliminar_cliente(id: UUID):
    result = supabase_client.table("clientes").delete().eq("id", str(id)).execute()
    if result.error:
        return HTMLResponse(f"<h1>Error eliminando cliente:</h1><p>{result.error.message}</p>", status_code=500)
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

@app.get("/citas", response_class=HTMLResponse)
async def citas(request: Request):
    clientes_resp = supabase_client.table("clientes").select("id, nombre, apellidos").order("nombre").execute()
    clientes = clientes_resp.data or []
    return templates.TemplateResponse("citas.html", {
        "request": request,
        "clientes": clientes,
        "api_key": SUPABASE_API_TOKEN,
    })

@app.get("/citas/nueva", response_class=HTMLResponse)
async def nueva_cita_form(request: Request, fecha: str = '', hora: str = ''):
    clientes_resp = supabase_client.table("clientes").select("id, nombre, apellidos").order("nombre").execute()
    clientes = clientes_resp.data or []
    return templates.TemplateResponse("cita_form.html", {
        "request": request,
        "clientes": clientes,
        "fecha": fecha,
        "hora": hora
    })

@app.post("/citas/nueva")
async def nueva_cita(
    cliente_id: UUID = Form(...),
    fecha: str = Form(...),
    hora: str = Form(...),
    notas: Optional[str] = Form(None),
    servicio: Optional[str] = Form(None)
):
    cliente_check = supabase_client.table("clientes").select("id").eq("id", str(cliente_id)).execute()
    if not cliente_check.data:
        return JSONResponse({"error": "Cliente no encontrado"}, status_code=404)

    if not validar_fecha_hora(fecha, hora):
        return JSONResponse({"error": "Fecha o hora no válidas"}, status_code=400)

    result = supabase_client.table("citas").insert({
        "cliente_id": str(cliente_id),
        "fecha": fecha,
        "hora": hora,
        "notas": notas,
        "servicio": servicio
    }).execute()

    if result.error:
        return JSONResponse({"error": result.error.message}, status_code=500)

    return RedirectResponse(url="/citas", status_code=status.HTTP_303_SEE_OTHER)

@app.get("/citas/editar/{id}", response_class=HTMLResponse)
async def editar_cita_form(request: Request, id: UUID):
    cita_resp = supabase_client.table("citas").select("*").eq("id", str(id)).single().execute()
    if not cita_resp.data:
        return HTMLResponse("<h1>Cita no encontrada</h1>", status_code=404)

    clientes_resp = supabase_client.table("clientes").select("id, nombre, apellidos").order("nombre").execute()
    clientes = clientes_resp.data or []

    return templates.TemplateResponse("cita_form.html", {
        "request": request,
        "cita": cita_resp.data,
        "clientes": clientes
    })

@app.post("/citas/editar/{id}")
async def editar_cita(
    id: UUID,
    cliente_id: UUID = Form(...),
    fecha: str = Form(...),
    hora: str = Form(...),
    notas: Optional[str] = Form(None),
    servicio: Optional[str] = Form(None)
):
    cliente_check = supabase_client.table("clientes").select("id").eq("id", str(cliente_id)).execute()
    if not cliente_check.data:
        return JSONResponse({"error": "Cliente no encontrado"}, status_code=404)

    if not validar_fecha_hora(fecha, hora):
        return JSONResponse({"error": "Fecha o hora no válidas"}, status_code=400)

    result = supabase_client.table("citas").update({
        "cliente_id": str(cliente_id),
        "fecha": fecha,
        "hora": hora,
        "notas": notas,
        "servicio": servicio
    }).eq("id", str(id)).execute()

    if result.error:
        return JSONResponse({"error": result.error.message}, status_code=500)

    if not result.data:
        return JSONResponse({"error": "Cita no encontrada o sin cambios"}, status_code=404)

    return RedirectResponse(url="/citas", status_code=status.HTTP_303_SEE_OTHER)

@app.post("/citas/cancelar/{id}")
async def cancelar_cita(id: UUID):
    cita_check = supabase_client.table("citas").select("*").eq("id", str(id)).execute()
    if not cita_check.data:
        return JSONResponse({"error": "Cita no encontrada"}, status_code=404)
    result = supabase_client.table("citas").delete().eq("id", str(id)).execute()
    if result.error:
        return JSONResponse({"error": result.error.message}, status_code=500)
    return RedirectResponse(url="/citas", status_code=status.HTTP_303_SEE_OTHER)

@app.get("/api/citas", dependencies=[Depends(verify_api_key)])
async def api_citas(
    start: Optional[str] = Query(None),
    end: Optional[str] = Query(None)
):
    query = supabase_client.table("citas").select(
        "id, cliente_id, fecha, hora, servicio, notas, clientes!inner(nombre, apellidos)"
    )

    # Filtro por rango fechas directo en Supabase
    if start:
        query = query.gte("fecha", start)
    if end:
        query = query.lte("fecha", end)

    response = query.execute()
    if response.error:
        return JSONResponse({"error": response.error.message}, status_code=500)

    citas = []
    for row in response.data:
        # Combinar fecha y hora para frontend si es necesario
        try:
            dt = datetime.strptime(f"{row['fecha']} {row['hora']}", "%Y-%m-%d %H:%M")
            start_iso = dt.isoformat()
        except Exception:
            start_iso = None

        citas.append({
            "id": row["id"],
            "cliente_id": row["cliente_id"],
            "cliente_nombre": f"{row['clientes']['nombre']} {row['clientes']['apellidos']}" if row.get("clientes") else "",
            "fecha": row["fecha"],
            "hora": row["hora"],
            "start": start_iso,
            "servicio": row.get("servicio"),
            "notas": row.get("notas"),
        })
    return citas

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))