# Land Records Management System

Django REST Framework + MongoDB + React + Leaflet

---

## Stack

| Layer | Technology |
|---|---|
| Backend framework | Django 4.2 + Django REST Framework |
| Database | MongoDB (Atlas or Community Server) |
| MongoDB driver | PyMongo 4.7 |
| Authentication | Custom JWT (PyJWT + bcrypt) backed by MongoDB |
| GIS backend | Shapely, PyProj, GeoJSON |
| GIS storage | MongoDB GeoJSON + 2dsphere indexes |
| Frontend | React 18 + React Leaflet + Zustand + Axios |
| Containerisation | Docker Compose |

---

## Project Structure

```
DjangoProject/
├── backend/
│   ├── config/            # Django settings, urls, wsgi
│   ├── core/
│   │   ├── db/            # MongoDB connection, indexes, schema validation
│   │   ├── middleware/    # Audit logging middleware
│   │   ├── utils/         # Helpers: pagination, responses, serializers, ID gen
│   │   └── management/commands/init_mongodb.py
│   ├── accounts/          # User auth (JWT, bcrypt) — no Django ORM
│   ├── land_records/      # Parcels, states, districts, blocks, villages
│   ├── gis_engine/        # Shapely validation, PyProj area, overlap detection
│   ├── ownership/         # Ownership history (never overwrites old records)
│   ├── mutations/         # Mutation requests and history
│   ├── disputes/          # Land dispute tracking
│   ├── surveys/           # Survey assignments + submissions with overlap check
│   ├── documents/         # Document upload and verification
│   ├── analytics/         # Aggregation pipeline dashboards + notifications
│   ├── manage.py
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/           # Axios API clients (auth, parcels, mutations…)
│   │   ├── store/         # Zustand auth store (persisted)
│   │   ├── components/    # Map (ParcelMap, OverlapChecker), Auth, Dashboard
│   │   └── pages/         # Login, Dashboard, Map, Parcels, Mutations…
│   ├── package.json
│   └── vite.config.js
├── docker/
│   ├── Dockerfile.backend
│   ├── Dockerfile.frontend
│   └── nginx.conf
├── docker-compose.yml
└── .env.example
```

---

## Quick Start

### 1 — Copy env file

```bash
cp .env.example .env
# Edit .env — set DJANGO_SECRET_KEY, JWT_SECRET_KEY, MONGODB_URI
```

### 2 — With Docker Compose (recommended)

```bash
docker-compose up --build
```

- Frontend → http://localhost
- Backend API → http://localhost:8000/api/
- MongoDB → localhost:27017

### 3 — Local development (no Docker)

**Backend**
```bash
cd backend
python -m venv venv
venv\Scripts\activate          # Windows
pip install -r requirements.txt
python manage.py init_mongodb  # Creates indexes + schema validators
python manage.py runserver
```

**Frontend**
```bash
cd frontend
npm install
npm run dev                    # http://localhost:3000
```

---

## MongoDB Collections (20)

| Collection | Purpose |
|---|---|
| users | Authentication credentials |
| user_profiles | Extended user info |
| states / districts / blocks / villages | Administrative hierarchy |
| land_parcels | Parcel records with GeoJSON geometry |
| ownership_records | Full ownership history (append-only) |
| land_documents | Document metadata |
| mutation_requests | Mutation applications |
| mutation_history | Per-step audit trail |
| land_disputes | Dispute cases |
| survey_assignments | Surveyor task assignments |
| survey_records | Submitted surveys + overlap flags |
| applications | General applications |
| application_history | Application audit trail |
| notifications | User notifications |
| audit_logs | System-wide audit log |
| land_use_categories | Reference data |
| parcel_geometry_history | Archived geometries |

---

## GIS Features

- **Coordinate system**: EPSG:4326 (lon, lat) for all stored GeoJSON
- **Geometry types**: Point, Polygon, MultiPolygon, LineString
- **2dsphere indexes**: land_parcels.geometry, survey_records.proposed_geometry, villages.geometry
- **Area calculation**: PyProj projects to local UTM zone — never raw degree arithmetic
- **Geospatial queries**: `$geoWithin`, `$geoIntersects`, `$near`, `$nearSphere`
- **Overlap detection**: MongoDB `$geoIntersects` for fast candidates → Shapely for precise intersection → officer review required before any record changes

---

## API Endpoints

| Prefix | Description |
|---|---|
| `POST /api/auth/login/` | Login → JWT tokens |
| `POST /api/auth/register/` | Register |
| `GET /api/land-records/parcels/` | List / search parcels |
| `GET /api/gis/feature-collection/` | GeoJSON for Leaflet |
| `POST /api/gis/overlap-check/` | Check polygon overlaps |
| `POST /api/gis/calculate-area/` | Calculate area (m²) |
| `GET /api/gis/parcels-near/` | Parcels near a point |
| `GET /api/ownership/<parcel_id>/history/` | Ownership history |
| `POST /api/mutations/` | Submit mutation request |
| `PATCH /api/mutations/<id>/` | Approve / reject mutation |
| `POST /api/surveys/records/` | Submit survey + auto overlap check |
| `POST /api/surveys/records/<id>/approve/` | Approve survey → update geometry |
| `GET /api/analytics/dashboard/` | Dashboard summary |
| `GET /api/analytics/notifications/` | User notifications |

---

## User Roles

| Role | Permissions |
|---|---|
| citizen | View parcels, file disputes, submit mutations |
| surveyor | Submit survey records |
| revenue_officer | Review mutations, disputes, surveys; transfer ownership |
| district_collector | All revenue_officer permissions |
| admin | Full access |
