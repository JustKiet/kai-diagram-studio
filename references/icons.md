# Diagram icons

Use an icon to reinforce the text label on a diagram element. Use a provider mark to identify the corresponding cloud or service. Keep vendor artwork in its original proportions and colours, and show vendor symbols in the key of a C4 deployment view.

`find_icons()` and `scripts/diagram.py --icons <query>` search the Lucide names and tags, plus these bundled cloud marks:

| Key | Artwork |
|---|---|
| `logo-aws` | Amazon Web Services logo |
| `logo-azure` | Microsoft Azure logo |
| `logo-google-cloud` | Google Cloud logo |
| `aws-ecs` | Amazon Elastic Container Service |
| `aws-rds` | Amazon Relational Database Service |
| `aws-elb` | Elastic Load Balancing |
| `aws-sqs` | Amazon Simple Queue Service |

Supply other product icons as local SVG or PNG files, obtained from the [AWS Architecture Icons](https://aws.amazon.com/architecture/icons/), [Azure Architecture Center](https://learn.microsoft.com/en-us/azure/architecture/icons/) or [Google Cloud icon library](https://cloud.google.com/icons). Use a `Path` object for a file and a string for a catalog key. The renderer embeds the asset in the generated HTML so the diagram renders without fetching it.

```python
from pathlib import Path
from diagram import comp

app = comp("app", Path("icons/cloud-run.svg"), "Cloud Run", "Runs the dispatch worker")
```

See [LICENSES.md](../LICENSES.md) for the bundled asset sources.
