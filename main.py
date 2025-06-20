import os
from uuid import UUID
from datetime import datetime
from fastapi import FastAPI, Request, Form, status, Depends, Header, HTTPException
from fastapi.responses import RedirectResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from dotenv import load_dotenv
from supabase import create_client
from fastapi.responses import JSONResponse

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

# ---------- CITAS ----------


# Ruta para mostrar la página de citas con clientes y API key para JS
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
    response = supabase_client.table("clientes").select("id, nombre, apellidos").order("nombre").execute()
    return templates.TemplateResponse("cita_form.html", {
        "request": request,
        "clientes": response.data or [],
        "fecha": fecha,
        "hora": hora
    })
# Crear nueva cita desde formulario
@app.post("/citas/nueva")
async def nueva_cita(
    cliente_id: UUID = Form(...),
    fecha: str = Form(...),
    hora: str = Form(...),
    notas: str = Form(None),
    servicio: str = Form(None)
):
    # Verifica cliente
    cliente_check = supabase_client.table("clientes").select("id").eq("id", str(cliente_id)).execute()
    if not cliente_check.data:
        return JSONResponse({"error": "Cliente no encontrado"}, status_code=404)
    result = supabase_client.table("citas").insert({
        "cliente_id": str(cliente_id),
        "fecha": fecha,
        "hora": hora,
        "notas": notas,
        "servicio": servicio
    }).execute()
    if result.error:
        return JSONResponse({"error": "Error al crear cita"}, status_code=500)
    return RedirectResponse(url="/citas", status_code=status.HTTP_303_SEE_OTHER)

@app.get("/citas/editar/{id}", response_class=HTMLResponse)
async def editar_cita_form(request: Request, id: UUID):
    cita = supabase_client.table("citas").select("*").eq("id", str(id)).single().execute()
    clientes = supabase_client.table("clientes").select("id, nombre, apellidos").execute()
    return templates.TemplateResponse("cita_form.html", {
        "request": request,
        "cita": cita.data,
        "clientes": clientes.data or []
    })

@app.post("/citas/editar/{id}", name="editar_cita")
async def editar_cita(
    id: UUID,
    cliente_id: UUID = Form(...),
    fecha: str = Form(...),
    hora: str = Form(...),
    notas: str = Form(...),
    servicio: str = Form(...)
):
    # Verificar si el cliente existe
    cliente_check = supabase_client.table("clientes").select("id").eq("id", str(cliente_id)).execute()
    if not cliente_check.data:
        return JSONResponse({"error": "Cliente no encontrado"}, status_code=404)

    result = supabase_client.table("citas").update({
        "cliente_id": str(cliente_id),
        "fecha": fecha,
        "hora": hora,
        "notas": notas,
        "servicio": servicio
    }).eq("id", str(id)).execute()

    if result.error is not None:
        return JSONResponse({"error": f"Error al editar cita: {result.error.message}"}, status_code=500)

    if not result.data:  # lista vacía = no se actualizó nada
        return JSONResponse({"error": "Cita no encontrada o sin cambios"}, status_code=404)

    return JSONResponse({"message": "Cita editada correctamente"})

@app.post("/citas/cancelar/{id}", name="cancelar_cita")
async def cancelar_cita(id: UUID):
    # Verificar si la cita existe antes de intentar cancelarla
    cita_check = supabase_client.table("citas").select("id").eq("id", str(id)).execute()
    if not cita_check.data:
        return JSONResponse({"error": "Cita no encontrada"}, status_code=404)

    # Proceder a eliminar la cita
    result = supabase_client.table("citas").delete().eq("id", str(id)).execute()

    if not result.data:
        return JSONResponse({"error": "No se pudo cancelar la cita"}, status_code=500)

    return JSONResponse({"message": "Cita cancelada correctamente"})

@app.get("/api/citas", dependencies=[Depends(verify_api_key)])
async def api_citas(start: str = None, end: str = None):

    # Validar las fechas si se proporcionan
    if start and end:
        try:
            start_date = datetime.fromisoformat(start)
            end_date = datetime.fromisoformat(end)
        except ValueError:
            return JSONResponse({"error": "Fechas no válidas"}, status_code=400)

    response = supabase_client.table("citas").select("id, cliente_id, fecha, hora, servicio, notas").execute()
    eventos = []

    if response.data:
        for row in response.data:
            hora = row.get("hora") or "00:00:00"

            # Ajustar hora si viene sin segundos (ejemplo: "10:00")
            if len(hora) == 5:
                hora += ":00"

            # Filtrar citas por fecha si se proporcionan
            if start and end:
                # Supongo que row['fecha'] es string ISO, convertir a datetime para comparar
                try:
                    fecha_cita = datetime.fromisoformat(row['fecha'])
                except Exception:
                    continue  # Si la fecha no es válida, la ignoramos

                if not (start_date <= fecha_cita <= end_date):
                    continue

            eventos.append({
                "id": row["id"],
                "title": row.get("servicio") or "Cita",
                "start": f"{row['fecha']}T{hora}",
                "extendedProps": {
                    "cliente_id": row.get("cliente_id"),
                    "notas": row.get("notas") or ""
                }
            })

    return JSONResponse(content=eventos)

@app.post(
    "/api/citas",
    dependencies=[Depends(verify_api_key)]
)
async def crear_cita(
    cliente_id: UUID = Form(...),
    fecha: str = Form(...),
    hora: str = Form(...),
    notas: str = Form(None),
    servicio: str = Form(None)
):
    # Verificar si el cliente existe
    cliente_check = supabase_client.table("clientes").select("id").eq("id", str(cliente_id)).execute()
    if not cliente_check.data:
        return JSONResponse({"error": "Cliente no encontrado"}, status_code=404)
    
    # Verificar que la fecha y hora sean válidas
    try:
        datetime.strptime(fecha, '%Y-%m-%d')
        datetime.strptime(hora, '%H:%M')
    except ValueError:
        return JSONResponse({"error": "Fecha o hora no válidas"}, status_code=400)
    
    # Insertar la cita
    result = supabase_client.table("citas").insert({
        "cliente_id": str(cliente_id),
        "fecha": fecha,
        "hora": hora,
        "notas": notas,
        "servicio": servicio
    }).execute()
    
    if result.error:
        return JSONResponse({"error": "Error al crear la cita"}, status_code=500)
    
    return JSONResponse({"message": "Cita creada"}, status_code=201)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))