"""Seven C4 views of a fictional dispatch system, with two dynamic layouts."""

import diagram
from c4 import boundary, diagram_key, element, relationship as link, render_view
from diagram import cell, col, grid, mermaid, row


ELEMENTS = {
    "dispatcher": ("Person", "Dispatcher", "Schedules carrier pickups.", "", "user-round"),
    "parcel": ("Software system", "Parcel Desk", "Books and tracks parcel pickups.", "", "package"),
    "carrier": ("Software system", "Carrier Network", "Confirms available pickup slots.", "", "truck"),
    "notify": ("Software system", "Notify Service", "Sends booking confirmation emails.", "", "mail"),
    "ops": ("Software system", "Operations Hub", "Monitors warehouse operations.", "", "activity"),
    "portal": ("Container", "Dispatch Portal", "Collects and tracks pickup requests.", "React", "panels-top-left"),
    "api": ("Container", "Dispatch API", "Coordinates bookings and status.", "Python with FastAPI", "server"),
    "store": ("Container", "Shipment Store", "Keeps booked pickups and status.", "PostgreSQL", "database"),
    "routes": ("Component", "Shipment Routes", "Validates incoming booking requests.", "FastAPI router", "route"),
    "booking": ("Component", "Booking Service", "Coordinates pickup creation.", "Python", "package"),
    "client": ("Component", "Carrier Client", "Translates carrier requests and replies.", "HTTPX", "truck"),
    "repo": ("Component", "Shipment Repository", "Persists bookings and status.", "SQLAlchemy", "database"),
}

STATIC_BASE = ("Solid cards identify elements within scope. Dashed cards identify supporting elements outside the "
               "scope. An arrow points from the initiator to the recipient.")


def static_key():
    """The key only mentions icons when the active theme draws them (classic does, plan does not)."""
    return STATIC_BASE + (" Icons illustrate the labelled roles." if diagram.THEME.get("icons") else "")
DYNAMIC_KEY = ("Numbers show the order of interactions. Arrows point from sender to recipient. HTTPS means "
               "Hypertext Transfer Protocol Secure. SQL means Structured Query Language.")
PROTOCOL_KEY = (" HTTPS means Hypertext Transfer Protocol Secure. SQL means Structured Query Language.")


def card(cid, *, outside=False, kind=None):
    label, name, description, tech, icon = ELEMENTS[cid]
    return element(cid, kind or label, name, description, tech, icon, external=outside)


def context(**options):
    body = grid(cell(1, 2, card("dispatcher", outside=True)),
                cell(2, 1, card("carrier", outside=True)), cell(2, 2, card("parcel")),
                cell(2, 3, card("notify", outside=True)),
                cols=3, row_gap=52, col_gap=110, style="padding:4px 6px")
    edges = [link("dispatcher", "parcel", "Books pickups"),
             link("parcel", "carrier", "Reserves\npickup slots", fs="left", ts="right"),
             link("parcel", "notify", "Requests\nconfirmations", fs="right", ts="left")]
    return render_view("c4_context", "System Context", "Parcel Desk", body, edges,
                       key=static_key(), **options)


def containers(**options):
    inner = grid(cell(1, 1, card("portal")), cell(1, 2, card("api")), cell(1, 3, card("store")),
                 cols=3, col_gap=96)
    system = boundary("system", "Software system", "Parcel Desk", inner,
                      "The application and its data store.")
    body = grid(cell(1, 1, card("dispatcher", outside=True)), cell(2, 1, system, span=3),
                cell(3, 1, card("carrier", outside=True)), cell(3, 3, card("notify", outside=True)),
                cols=3, row_gap=60, col_gap=80)
    edges = [link("dispatcher", "portal", "Books pickups", "HTTPS", ff=.92, tf=.92, lt=.28),
             link("portal", "api", "Submits\nbooking", "HTTPS", fs="right", ts="left"),
             link("api", "store", "Writes\nshipment", "SQL", fs="right", ts="left"),
             link("api", "carrier", "Reserves carrier slot", "HTTPS", ff=.23, lt=.46),
             link("api", "notify", "Requests confirmation", "HTTPS", ff=.77, lt=.48)]
    return render_view("c4_containers", "Container Diagram", "Parcel Desk", body, edges,
                       key=static_key() + " The shaded area is the software system boundary. The cylinder marks the database." + PROTOCOL_KEY,
                       **options)


def components(**options):
    inner = grid(cell(1, 1, card("routes")), cell(1, 2, card("booking")), cell(1, 3, card("client")),
                 cell(2, 2, card("repo")), cols=3, col_gap=98, row_gap=50)
    api = boundary("api-scope", "Container", "Dispatch API", inner,
                   "Python with FastAPI · Booking API.")
    body = grid(cell(1, 1, card("portal", outside=True)), cell(2, 1, api, span=3),
                cell(3, 2, card("store", outside=True)), cell(3, 3, card("carrier", outside=True)),
                cols=3, row_gap=46, col_gap=80)
    edges = [link("portal", "routes", "Submits booking", "HTTPS", ff=.88, tf=.88, lt=.28),
             link("routes", "booking", "Delegates\nbooking", fs="right", ts="left"),
             link("booking", "client", "Requests\ncarrier slot", fs="right", ts="left"),
             link("booking", "repo", "Saves booking"), link("repo", "store", "Inserts shipment", "SQL"),
             link("client", "carrier", "Reserves slot", "HTTPS", lt=.72)]
    return render_view("c4_components", "Component Diagram", "Dispatch API", body, edges, width=1250,
                       key=static_key() + " The shaded area is the container boundary. The cylinder marks the database." + PROTOCOL_KEY,
                       **options)


def code(**options):
    service = element("service", "Class", "BookingService", "Coordinates pickup creation.", "Python", "package",
                      details=("create(request): Booking",))
    client = element("gateway", "Protocol interface", "CarrierGateway", "Defines the carrier port.", "Python", "plug",
                     details=("reserve(slot): str",))
    repo = element("repository", "Protocol interface", "BookingRepository", "Defines the storage port.", "Python",
                   "database", details=("save(booking): None",))
    result = element("record", "Data class", "Booking", "Holds a confirmed pickup.", "Python", "file-text",
                     details=("carrier_reference: str", "status: BookingStatus"))
    inner = grid(cell(1, 2, service), cell(2, 1, client), cell(2, 2, result), cell(2, 3, repo),
                 row_gap=64, col_gap=93)
    body = boundary("booking-scope", "Component", "Booking Service", inner, "Python · coordinates pickup creation.")
    edges = [link("service", "gateway", "Calls reserve", ff=.2, lt=.52),
             link("service", "record", "Creates booking"),
             link("service", "repository", "Calls save", ff=.8, lt=.52)]
    return render_view("c4_code", "Code Diagram", "Booking Service", body, edges,
                       key="Cards name code elements and list selected Python signatures. Directed arrows show calls "
                           "or object creation. The shaded area is the component boundary.", **options)


def landscape(**options):
    internal = boundary("operations-scope", "Department", "Fulfilment Operations",
                        row(card("parcel"), card("ops"), gap=110), "Warehouse dispatch and monitoring.")
    body = grid(cell(1, 1, card("dispatcher", outside=True)), cell(2, 1, internal, span=2),
                cell(3, 1, card("carrier", outside=True)), cell(3, 2, card("notify", outside=True)),
                cols=2, row_gap=60, col_gap=100)
    edges = [link("dispatcher", "parcel", "Books pickups", ff=.86, tf=.86), link("parcel", "carrier", "Reserves carrier slots"),
             link("parcel", "notify", "Requests booking emails", ff=.76, tf=.18, lt=.55),
             link("ops", "notify", "Requests warehouse alerts", tf=.78)]
    return render_view("c4_landscape", "System Landscape", "Fulfilment Operations", body, edges,
                       key=static_key() + " The shaded area is the department scope.", **options)


def dynamic(**options):
    body = grid(cell(1, 1, card("dispatcher", outside=True)), cell(1, 2, card("portal")),
                cell(2, 2, card("api")), cell(2, 3, card("carrier", outside=True)),
                cell(3, 2, card("store")), cols=3, row_gap=62, col_gap=120)
    edges = [link("dispatcher", "portal", "Books\npickup", "HTTPS", step=1, fs="right", ts="left"),
             link("portal", "api", "Submits booking", "HTTPS", step=2),
             link("api", "carrier", "Reserves\ncarrier slot", "HTTPS", step=3, fs="right", ts="left"),
             link("api", "store", "Saves shipment", "SQL", step=4)]
    return render_view("c4_dynamic", "Dynamic Diagram", "Book a pickup · Collaboration", body, edges,
                       key=DYNAMIC_KEY + " Dashed cards identify external participants. The cylinder marks the database.", **options)


def dynamic_sequence(**options):
    script = """sequenceDiagram
    autonumber
    participant D as Dispatcher<br/>Person<br/>Schedules pickups
    participant P as Dispatch Portal<br/>Container · React<br/>Collects requests
    participant A as Dispatch API<br/>Container<br/>Python with FastAPI<br/>Books pickups
    participant C as Carrier Network<br/>External system<br/>Confirms slots
    participant S as Shipment Store<br/>Container<br/>PostgreSQL<br/>Keeps bookings
    D->>P: Books pickup (HTTPS)
    P->>A: Submits booking (HTTPS)
    A->>C: Reserves carrier slot (HTTPS)
    A->>S: Saves shipment (SQL)
    """
    return mermaid("c4_dynamic_sequence", script, "C4 Dynamic Diagram · Book a pickup · Sequence", width=1200,
                   footer=diagram_key(DYNAMIC_KEY + " Vertical lines are participant lifelines."), **options)


def deployment(**options):
    browser = element("browser", "Deployment node", "Dispatcher’s browser", "Runs the portal interface.",
                      "Web browser", "panels-top-left", external=True)
    ingress = element("lb", "Infrastructure node", "Application Load Balancer", "Routes requests to Parcel Desk.",
                      "Elastic Load Balancing", "aws-elb")
    compute = boundary("ecs", "Deployment node", "Amazon Elastic Container Service",
                       row(card("portal", kind="Container instance"), card("api", kind="Container instance"), gap=85),
                       "Runs the application tasks.", "aws-ecs")
    storage = boundary("rds", "Deployment node", "Amazon Relational Database Service",
                       card("store", kind="Container instance"), "Hosts the PostgreSQL database.", "aws-rds")
    regional = grid(cell(1, 1, ingress), cell(1, 2, compute), cell(1, 3, storage),
                    cols=3, col_gap=68, template=".91fr 2.2fr 1fr")
    region = boundary("region", "Deployment node", "Amazon Web Services · Ireland region", regional,
                      "Production environment for Parcel Desk.", "logo-aws")
    body = grid(cell(1, 1, browser), cell(1, 2, region), cols=2, col_gap=82, template="160px minmax(0, 1fr)")
    edges = [link("browser", "lb", "Opens\nportal", "HTTPS", fs="right", ts="left"),
             link("lb", "portal", "Forwards\nweb request", "HTTPS", fs="right", ts="left"),
             link("portal", "api", "Submits\nbooking", "HTTPS", fs="right", ts="left"),
             link("api", "store", "Writes\nshipment", "SQL", fs="right", ts="left")]
    icons = (("logo-aws", "Amazon Web Services"), ("aws-elb", "Elastic Load Balancing"),
             ("aws-ecs", "Amazon Elastic Container Service"), ("aws-rds", "Amazon Relational Database Service"))
    return render_view("c4_deployment", "Deployment Diagram", "Parcel Desk · Production", body, edges, icons=icons, width=1350,
                       key="Shaded areas show deployment nodes. Nested cards show running instances. The dashed "
                           "card is outside the cloud. The cylinder marks the database. Arrows show call direction."
                           + PROTOCOL_KEY, **options)
