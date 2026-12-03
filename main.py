from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from recipes_api import router as recipes_router
from scan_api import router as scan_router
from auth_api import router as auth_router
from transit_api import router as transit_router
from user_lists_api import router as user_lists_router

app = FastAPI(title="Sparlio")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(recipes_router)
app.include_router(scan_router)
app.include_router(auth_router)
app.include_router(transit_router)
app.include_router(user_lists_router)

@app.get("/")
async def home():
    return FileResponse("index.html", media_type="text/html")

@app.get("/manifest.json")
async def serve_manifest():
    return FileResponse("manifest.json", media_type="application/manifest+json")

@app.get("/auth_widget.js")
async def serve_auth_widget():
    return FileResponse("auth_widget.js", media_type="application/javascript")

@app.get("/camera_scanner.js")
async def serve_camera_scanner():
    return FileResponse("camera_scanner.js", media_type="application/javascript")

@app.get("/delivery_address.js")
async def serve_delivery_address():
    return FileResponse("delivery_address.js", media_type="application/javascript")

@app.get("/transit_helper.js")
async def serve_transit_helper():
    return FileResponse("transit_helper.js", media_type="application/javascript")

@app.get("/location_picker.js")
async def serve_location_picker():
    return FileResponse("location_picker.js", media_type="application/javascript")

@app.get("/cloud_lists_sync.js")
async def serve_cloud_lists_sync():
    return FileResponse("cloud_lists_sync.js", media_type="application/javascript")
