import os
from uuid import UUID, uuid4
from fastapi import FastAPI, Request, Form, status, Depends, Header, HTTPException, Query, Path
from fastapi.responses import RedirectResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from dotenv import load_dotenv
from supabase import create_client
from typing import Optional
from datetime import datetime, date
from dateutil.parser import isoparse  

load_dotenv()

SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_SERVICE_ROLE_KEY = os.environ.get("SUPABASE_SERVICE_ROLE_KEY")
SUPABASE_API_TOKEN = os.environ.get("SUPABASE_API_TOKEN")

supabase_client = create_client(SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY)

app = FastAPI()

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


# ---------- CITAS ----------

@app.get("/citas", response_class=HTMLResponse)
async def citas(request: Request):
    clientes = supabase_client.table("clientes").select("id, nombre, apellidos").order("nombre").execute()
    return templates.TemplateResponse("citas.html", {
        "request": request,
        "clientes": clientes.data or [],
        "api_key": SUPABASE_API_TOKEN,
    })


@app.get("/citas/nueva", response_class=HTMLResponse)
async def nueva_cita_form(request: Request, fecha: str = '', hora: str = ''):
    response = supabase_client.table("clientes").select("id, nombre, apellidos").order("nombre").execute()
    return templates.TemplateResponse("cita_form.html", {
        "request": request,
        "clientes": response.data or [],
        "fecha": fecha,
        "hora": hora
    })


@app.post("/citas/nueva", name="nueva_cita")
async def nueva_cita(
    cliente_id: UUID = Form(...),
    fecha: str = Form(...),
    hora: str = Form(...),
    notas: str = Form(None),
    servicio: str = Form(None)
):
    result = supabase_client.table("citas").insert({
        "cliente_id": str(cliente_id),
        "fecha": fecha,
        "hora": hora,
        "notas": notas,
        "servicio": servicio
    }).execute()

    if result.error is not None:
        return JSONResponse({"error": f"Error al crear la cita: {result.error.message}"}, status_code=500)

    if not result.data:
        return JSONResponse({"error": "Error desconocido al crear la cita"}, status_code=500)

    return JSONResponse({"message": "Cita creada"})


@app.get("/citas/editar/{id}", response_class=HTMLResponse)
async def editar_cita_form(request: Request, id: UUID):
    cita = supabase_client.table("citas").select("*").eq("id", str(id)).single().execute()
    clientes = supabase_client.table("clientes").select("id, nombre, apellidos").order("nombre").execute()
    if not cita.data:
        return HTMLResponse("<h1>Cita no encontrada</h1>", status_code=404)
    return templates.TemplateResponse("cita_form.html", {
        "request": request,
        "cita": cita.data,
        "clientes": clientes.data or []
    })


@app.post("/citas/cancelar/{id}", name="cancelar_cita")
async def cancelar_cita(id: UUID):
    result = supabase_client.table("citas").delete().eq("id", str(id)).execute()

    if result.error is not None or not result.data:
        return JSONResponse({"error": "Cita no encontrada o no se pudo cancelar"}, status_code=404)

    return JSONResponse({"message": "Cita cancelada correctamente"})


@app.post("/citas/editar/{id}", name="editar_cita")
async def editar_cita(
    id: UUID,
    cliente_id: UUID = Form(...),
    fecha: str = Form(...),
    hora: str = Form(...),
    notas: Optional[str] = Form(None),
    servicio: Optional[str] = Form(None)
):
    result = supabase_client.table("citas").update({
        "cliente_id": str(cliente_id),
        "fecha": fecha,
        "hora": hora,
        "notas": notas,
        "servicio": servicio
    }).eq("id", str(id)).execute()

    if result.error is not None:
        return JSONResponse({"error": f"Error al editar cita: {result.error.message}"}, status_code=500)

    if not result.data:
        return JSONResponse({"error": "Cita no encontrada o sin cambios"}, status_code=404)

    return JSONResponse({"message": "Cita editada correctamente"})


# --- API REST para Citas (con filtros por fecha, para frontend JS) ---

@app.get("/api/citas", dependencies=[Depends(verify_api_key)])
async def api_citas(
    start: Optional[str] = Query(None),
    end: Optional[str] = Query(None)
):
    try:
        if start and end:
            fecha_inicio = isoparse(start).date().isoformat()
            fecha_fin = isoparse(end).date().isoformat()
            query = supabase_client.table("citas").select("*").gte("fecha", fecha_inicio).lte("fecha", fecha_fin)
        else:
            query = supabase_client.table("citas").select("*")
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Error al analizar fechas: {str(e)}")

    response = query.execute()
    if response.error:
        raise HTTPException(status_code=500, detail=response.error.message)

    eventos = []
    for row in response.data:
        hora = row.get("hora", "00:00")
        if len(hora) == 5:
            hora += ":00"

        eventos.append({
            "id": row["id"],
            "title": row.get("servicio") or "Cita",
            "start": f"{row['fecha']}T{hora}",
            "extendedProps": {
                "cliente_id": row.get("cliente_id"),
                "notas": row.get("notas", ""),
                "confirmada": row.get("confirmada"),
                "cancelada": row.get("cancelada")
            }
        })

    return JSONResponse(content=eventos)

@app.post("/api/citas", dependencies=[Depends(verify_api_key)])
async def crear_cita(request: Request):
    try:
        data = await request.json()
        print("📥 Datos recibidos:", data)  # Esto te saldrá en los logs de Heroku

        cliente_id = data.get("cliente_id")
        fecha = data.get("fecha")
        hora = data.get("hora")
        notas = data.get("notas", "")
        servicio = data.get("servicio", "")

        # Validación de campos obligatorios
        if not all([cliente_id, fecha, hora, servicio]):
            raise HTTPException(status_code=400, detail="Faltan campos obligatorios")

        # Validación de formatos
        try:
            datetime.strptime(fecha, "%Y-%m-%d")
            datetime.strptime(hora, "%H:%M")
        except ValueError:
            raise HTTPException(status_code=400, detail="Formato de fecha u hora inválido")

        nueva_id = uuid4()
        resp = supabase_client.table("citas").insert({
            "id": str(nueva_id),
            "cliente_id": str(cliente_id),
            "fecha": fecha,
            "hora": hora,
            "notas": notas,
            "servicio": servicio
        }).execute()

        if resp.error:
            raise HTTPException(status_code=500, detail=resp.error.message)

        return JSONResponse(
            status_code=201,
            content={
                "message": "Cita creada correctamente",
                "id": str(nueva_id)
            }
        )

    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Error al procesar la cita: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))
