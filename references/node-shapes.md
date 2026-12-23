# Node shapes

Give each visual difference a job. Use ordinary cards for services or software systems, leave room for their names, and use a specific outline when the diagram needs to distinguish storage, messaging or control flow. Keep the written role and technology where applicable. A service that talks to RabbitMQ is still a service.

| `shape=` | Silhouette | Use for |
|---|---|---|
| `card` | Rounded rectangle | Applications, services or composite runtime groups |
| `database` | Cylinder | PostgreSQL, database services and persistent database stores |
| `object-storage` | Tapered bucket | MinIO, blob storage and object buckets |
| `queue` | Rounded channel with end rails | Message queues and broker nodes |
| `stream` | Slanted rectangle | Event streams such as Redis Streams |
| `cache` | Layered rectangle | Short-lived lookup or response caches |
| `document` | Page with a folded corner | One file or document in a data-flow view |
| `decision` | Pointed sides with room for a question | Conditions with labeled branches |
| `terminal` | Capsule | Start and end points in activity or state views |

```python
from c4 import element
from diagram import comp

files = comp("files", "archive", "Document bytes", "MinIO", shape="object-storage")
db = element("db", "Container", "Metadata store", "Stores document metadata", "PostgreSQL",
             "database", shape="database")
```

If `shape=` is omitted, `comp()` can choose a silhouette from unambiguous names and known icons. `c4.element()` also considers the technology on runtime resources. An explicit `shape=` wins. Use `shape="card"` to keep a conventional card or when a node intentionally groups several resource types. Preserve labeled AWS, Azure and Google Cloud marks where the platform matters.

Add a key for the silhouettes actually used in a C4 or architecture diagram. Use written labels alongside the shapes so the diagram works in grayscale and at reduced size. On externally laid-out fixed-size cards, check that wrapped text clears the outline near angled sides and curved tops. Diagram Studio routes connectors to the rendered silhouette when possible.
