# OSS Data Tools Landscape

A landscape of **open-source** solutions for building a **composable data platform**:
an inventory by function, a classification by data flow, licenses, and an interactive report.

> **[Open the interactive report](docs/)** — search, filters (category, section, license,
> criteria) and sorting (stars, dates), with top/flop and recent/stale cues. Hosted on
> GitHub Pages, and also works when opened directly.

## Navigation

**Catalogues** — open-source tools inventoried by function:

- [Ingestion & Transport](01.ingestion_and_transport.md) — replication, event/stream, log collection, change data capture (CDC)
- [Storage](02.storage.md) — file formats, object storage, table/metadata layers, vector stores
- [Query & Processing](03.query_and_processing.md) — query engines, stream & batch, dataframes, OLAP, time-series
- [Analysis & Output](04.analysis_and_output.md) — viz frameworks, BI, dashboards, web analytics
- [Platform Management](05.platform_management.md) — orchestration, data quality, governance, automation, green IT

**Cross-cutting analyses** — the same tools, seen differently:

- [Classification by data flow](06.classification_par_flux.md) — streaming / micro-batching / batching, as documented by each tool
- [Flow × Function matrix](07.matrice_flux_fonction.md) — function and documented processing modes
- [Visualisations](08.visualisations_classification.md) — counts, example architectures, decision tree

**Resources**:

- [Interactive report](docs/) — search, filter and sort every tool (table view, top/flop, recent/stale)
- [Licenses](09.licenses.md) — license families, limits and possibilities
- [Commercial landscape](commercial/) — commercial products covering the same functions
- [Profile guides](company/) — example stacks by context

**Sister project**: [OSS AI Tools Landscape](https://github.com/olexya/oss-ai-tools-landscape),
the same approach applied to AI platforms.

## Project goals

- Identify the open-source solutions available on the market to build a composable data
  platform (note: this list may not be exhaustive, given the sheer number of solutions).
- Demonstrate how they work through a simple example implementation:
  [github.com/olexya/data-games-viz](https://github.com/olexya/data-games-viz).

## Market study

### Navigating the open-source data landscape

In today's data-driven world, a myriad of open-source solutions are available to process,
analyze and manage data. This abundance offers flexibility and power, but can also be
overwhelming for organizations trying to pick the right tools for their needs.

### The challenge of choice

The open-source community has developed numerous solutions covering the whole data chain
(ingestion, storage, query & processing, analysis, platform management).

<img src="platform.png" alt="Overview" style="width:800px;"/>

While this diversity is a testament to the field's innovation, it makes decision-making
complex and time-consuming for teams building or evolving their data infrastructure.

### How to read the tables

- **Meets Criteria** is "Yes" when a project has more than 40 contributors, more than 500 stars
  and a commit in the last 12 months, is not archived, and is not declared unmaintained by its authors.
- Stopped projects stay listed with "No" and the date of their last update.
- **Creation Date** is the creation date of the GitHub repository; a project may be older.
- **Last Release** is the latest release, or the latest version tag when a project publishes no release.
  "No release" means that the repository has neither.
- **Contributors** are those counted by GitHub.
- Stars measure visibility, not quality.
- Some solutions are source-available rather than open source: see [Licenses](09.licenses.md).

### Method

- Figures, dates and licenses come from GitHub and are refreshed automatically twice a week.
- Descriptions, licenses GitHub does not recognize, and processing modes were checked on
  official sources in January 2027. What could not be confirmed is left out.
- The site is published only if every listed tool has complete information.
- This list is not exhaustive. Corrections are welcome through an issue.

## A working prototype

An application to explore [Steam](https://store.steampowered.com) statistics.

It uses [Kestra](https://kestra.io), [dbt](https://www.getdbt.com),
[Evidence](https://evidence.dev) and [PostgreSQL](https://www.postgresql.org).

Get the project: [github.com/olexya/data-games-viz](https://github.com/olexya/data-games-viz)
