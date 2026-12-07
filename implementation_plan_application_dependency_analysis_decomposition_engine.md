# Implementation Plan: Application Dependency Analysis & Decomposition Engine

Based on the files and findings you've summarized, I recommend building a **deterministic Application Dependency Analysis Engine** that connects ServiceNow application relationships with CMDB, Axonius, and RVTools infrastructure information.

The objective is not simply to identify servers belonging to an application. It is to understand **how applications are connected, which resources they share, what migration risks exist, and which applications may need to migrate together.**

This capability can subsequently feed your Cloud Migration Cost & Savings Estimator.

The plan below uses your previous analysis as the starting point. The underlying files will need to be inspected before confirming their exact columns and join keys.

---

## 1. Overall Solution Architecture

I recommend the following workflow:

```text
                APPLICATION ID
                      |
                      v
            Application Discovery
                      |
                      v
        Application Relationship Data
                      |
            +---------+---------+
            |                   |
            v                   v
      VISUAL-GROUP         ServiceNow
            |                   |
            +---------+---------+
                      |
                      v
            Relationship Resolver
                      |
            +---------+---------+
            |                   |
            v                   v
  Application Services   Other Applications
            |
            v
    Infrastructure Mapping
            |
      +-----+-----+-----+
      |           |     |
      v           v     v
    CMDB       Axonius RVTools
      |           |     |
      +-----+-----+-----+
            |
            v
      Component Classification
            |
            v
      Dependency Graph Engine
            |
      +-----+-----+-----+
      |           |     |
      v           v     v
   Direct      Shared   Indirect
Dependencies  Resources Dependencies
      |           |     |
      +-----+-----+-----+
            |
            v
       Migration Analysis
            |
      +-----+-----+-----+
      |           |     |
      v           v     v
  Migration   Migration Component
   Groups       Risks      BOM
                  |
                  v
         Cloud Cost Estimator
```

**Key principle:** Every relationship must have supporting evidence. The system should never automatically convert shared infrastructure into a confirmed application dependency.

---

## 2. Understand the Purpose of Each File

Your files serve different purposes. We should not merge everything into one large table immediately.

Instead, each file should contribute specific information to a normalized data model.

| File | Primary purpose | What we should extract |
| :--- | :--- | :--- |
| `VISUAL-GROUP.csv` | Application grouping | Application identifiers, object references, possible shared resources |
| `BA_AS_Server_No_Filter==DO_NOT_RUN==.csv` | Application relationships | Business application $\rightarrow$ application service $\rightarrow$ server |
| `cmdb_ci_server.csv` | Server configuration | Hostname, IP, OS, operational status |
| `axonius-devices_2026-11-03T02-04-53UTC.csv` | Discovered devices | Hostnames, IPs, technology attributes, device details |
| `ARM ServiceNow Data.xlsx` | Application assessment | Application metadata, technology, infrastructure references |
| `RVTools` Excel exports | VMware infrastructure | VM specifications, CPU, memory, storage, VMware relationships |

### Recommended source priorities

For the initial implementation:

**Primary relationship source**
* ServiceNow application-to-service-to-server relationships.

**Supporting relationship source**
* VISUAL-GROUP object references.

**Infrastructure enrichment**
* CMDB server inventory.
* Axonius discovery.
* RVTools exports.

**Application assessment**
* ARM ServiceNow data.

This separation is important because RVTools can establish that a VM exists, but it generally cannot establish which business application owns that VM without additional relationship information.

---

## 3. Phase 1: Inspect and Normalize the Files

Before analyzing dependencies, we need to understand the actual structure of the files.

### Step 1.1: Profile every file

For each CSV and Excel workbook, identify:
* Available columns and worksheets
* Number of records
* Unique identifiers
* Missing values
* Duplicate records
* Relationship fields
* Date and timestamp fields
* Hostname and IP formats

For the RVTools files, determine whether they are complete inventory snapshots or incremental exports.

### Step 1.2: Create standardized identifiers

Different systems may represent the same server differently.

For example:

| Source | Server identifier |
| :--- | :--- |
| ServiceNow | `APPSRV01` |
| CMDB | `appsrv01` |
| Axonius | `appsrv01.example.internal` |
| RVTools | `appsrv01` |

These could represent the same machine, but we should verify using additional identifiers.

**Recommended matching hierarchy:**
1. Exact authoritative CI or device ID
2. VM UUID or another stable infrastructure identifier
3. Exact hostname plus domain
4. Normalized hostname with supporting IP or environment evidence
5. Manual review when identifiers conflict

Do not automatically merge devices solely because they share a short hostname or IP address.

### Step 1.3: Handle historical records

Your previous analysis identified retired servers with names similar to operational production servers.

The engine must distinguish:
* Operational
* Retired
* Decommissioned
* Unknown

It should also retain historical relationships without including retired infrastructure in the current migration BOM unless explicitly required.

### Deliverable
**Normalized inventory tables**
* Applications
* Application services
* Servers
* Devices
* Virtual machines
* Relationships

---

## 4. Phase 2: Build the Application Relationship Resolver

This is the foundation of the dependency engine.

Start with the ServiceNow relationship export.

**Example: `APM0000001`**
Your previous analysis identified:

```text
APM0000001
Sample Monitoring App
      |
      v
BSN0000001
Sample Monitoring App - AS
  |
  +-- appsrv01
  |
  +-- appsrv02
  |
  +-- dbsrv01
  |
  +-- dbsrv02
```

This establishes the application-to-service-to-server chain reported in your summary.

It does not establish which databases Sample Monitoring App monitors.

### Step 2.1: Build relationship tables

Create a normalized table such as:

| Source ID | Target ID | Relationship |
| :--- | :--- | :--- |
| `APM0000001` | `BSN0000001` | Consumes service |
| `BSN0000001` | `appsrv01` | Depends on server |
| `BSN0000001` | `appsrv02` | Depends on server |
| `BSN0000001` | `dbsrv01` | Depends on server |
| `BSN0000001` | `dbsrv02` | Depends on server |

Each record should also retain:
* Source file
* Source row or record identifier
* Original relationship type
* Discovery date
* Validation status

### Step 2.2: Resolve all services

For an application ID:
1. Find the business application.
2. Identify its application services.
3. Identify all resources connected to those services.
4. Resolve the associated infrastructure records.
5. Identify unresolved references.

### Deliverable
**Application-to-Service-to-Infrastructure Mapping Engine**

---

## 5. Phase 3: Identify Shared Infrastructure

This is where the analysis becomes particularly useful.

Suppose the normalized relationships show:

```text
Application A
      |
      v
  Service A
      |
      v
   Server X
      ^
      |
  Service B
      ^
      |
Application B
```

Both applications depend on Server X.

This establishes a shared infrastructure relationship.

It does **not** establish that Application A directly communicates with Application B.

### Recommended algorithm

For every infrastructure resource:
1. Identify all associated application services.
2. Resolve the business applications consuming those services.
3. Count distinct applications.
4. Flag resources associated with multiple applications.
5. Preserve the relationship paths.

### Example output

| Application A | Application B | Shared resource | Relationship |
| :--- | :--- | :--- | :--- |
| Alpha Advisor Site | Alpha Balancing Engine | `shrsrv01` | Shared infrastructure |
| Beta Event Publisher | Beta Audit Service | `shrsrv02` | Shared infrastructure |
| Gamma Member Service | Gamma Security Service | `shrsrv03` | Shared infrastructure |

These are examples from your previous findings and remain candidate shared-resource associations until validated against the relevant source records.

### Deliverable
**Shared Infrastructure Analysis Report**

For each application:
* Shared servers
* Other associated applications
* Relationship evidence
* Resource ownership status
* Potential migration considerations

---

## 6. Phase 4: Discover Application Dependencies

This is different from shared infrastructure analysis.

I recommend separating dependencies into three categories.

### Category A: Confirmed dependencies
Relationships explicitly established by evidence.

**Examples:**
* ServiceNow dependency relationship between applications.
* Verified service-to-service communication.
* Explicit database connection configuration.
* Observed application communication supported by validated endpoint attribution.

### Category B: Potential dependencies
Relationships suggested by available information but not yet proven.

**Examples:**
* Two applications sharing a database instance.
* Applications associated with the same middleware server.
* Applications grouped together in VISUAL-GROUP.
* Applications using shared infrastructure.

### Category C: Unknown dependencies
Relationships that cannot be determined from the available data.

**Examples:**
* Database monitoring targets not recorded in the CMDB.
* Undocumented API integrations.
* Missing network communication evidence.

### Important distinction
**A confirmed shared database instance is not necessarily a confirmed application-to-application dependency.**

The applications might access different databases on the same instance.

Similarly, an observed network connection does not automatically establish a business dependency.

### Deliverable
**Evidence-Based Application Dependency Matrix**

| Source | Target | Relationship | Evidence status |
| :--- | :--- | :--- | :--- |
| `APP001` | `Service A` | Consumes service | Confirmed |
| `Service A` | `VM001` | Uses infrastructure | Confirmed |
| `APP001` | `APP002` | Shared `VM001` | Confirmed association |
| `APP001` | `APP003` | Possible integration | Requires validation |

---

## 7. Phase 5: Application Decomposition

Once we know the application services and infrastructure, we can identify its technical components.

For Phase 1, I recommend **infrastructure-oriented decomposition**, not automatic microservice decomposition.

### Component classification

Classify infrastructure into:

| Component | Examples |
| :--- | :--- |
| **Web** | IIS, Nginx, Apache |
| **Application** | Java, .NET, application servers |
| **Database** | Db2, SQL Server, Oracle, PostgreSQL |
| **Batch** | Scheduled jobs and batch services |
| **Integration** | API gateways, middleware, messaging |
| **Shared platform** | Kubernetes clusters, shared infrastructure |

Classification should use verified technology attributes, configuration, and deployment metadata.

**Example**

```text
Application APP001
      |
      +-- Web Tier
      |     |
      |     +-- VM001
      |
      +-- Application Tier
      |     |
      |     +-- VM002
      |     +-- VM003
      |
      +-- Database Tier
      |     |
      |     +-- VM004
      |
      +-- Batch Tier
            |
            +-- VM005
```

If the available evidence identifies a Java process but not its actual application role, classify it as a candidate application component requiring validation.

### Deliverable
**Application Component Inventory**

| Application | Component | Server | Technology | Validation |
| :--- | :--- | :--- | :--- | :--- |
| `APP001` | Web | `VM001` | IIS | Confirmed |
| `APP001` | Application | `VM002` | Java | Confirmed |
| `APP001` | Database | `VM004` | Db2 | Confirmed |

*Illustrative structure, not actual inventory records.*

---

## 8. Phase 6: Build the Dependency Graph

Now combine the normalized relationship tables into a graph.

I recommend using Python with NetworkX for the initial implementation.

You do not need AI or a graph database for the prototype.

### Graph node types
* Business Application
* Application Service
* Server
* Virtual Machine
* Database
* Network Endpoint
* Shared Infrastructure

### Graph edge types
* `CONSUMES_SERVICE`
* `DEPENDS_ON`
* `HOSTED_ON`
* `CONNECTS_TO`
* `ACCESSES_DATABASE`
* `SHARES_RESOURCE`

Every edge should contain its source evidence and validation status.

**Example**

```text
APP001
  |
  | CONSUMES_SERVICE
  v
SERVICE001
  |
  | HOSTED_ON
  v
VM001
  ^
  | HOSTED_ON
  |
SERVICE002
  ^
  | CONSUMES_SERVICE
  |
APP002
```

The graph establishes that `APP001` and `APP002` share `VM001`.

It should not create a direct `DEPENDS_ON` edge between them without additional evidence.

### Dependency depth

Support configurable traversal:

| Depth | Analysis |
| :--- | :--- |
| 1 | Direct application relationships |
| 2 | Application services and immediate resources |
| 3 | Related infrastructure and other associated services |
| 4+ | Wider dependency network |

The graph should distinguish traversal depth from dependency strength.

A path containing shared infrastructure is not equivalent to a confirmed application dependency, regardless of its length.

### Deliverable
**Application Dependency Graph**

Searchable by APM application ID.

---

## 9. Phase 7: Identify Potential Migration Groups

This is where dependency analysis supports application modernization.

The objective is to identify applications that:
* May need coordinated migration.
* Depend on shared infrastructure.
* Have confirmed runtime dependencies.
* Require migration sequencing.
* Need additional assessment before migration.

### Recommended grouping rules

| Condition | Recommendation |
| :--- | :--- |
| Confirmed critical application dependency | Assess coordinated migration |
| Shared database with tightly coupled data access | Investigate joint migration |
| Shared application server | Evaluate separation or coordinated migration |
| Shared network infrastructure | Assess connectivity and routing impacts |
| Shared monitoring infrastructure | Plan monitoring continuity |
| No identified dependency | Independent migration may be feasible, subject to validation |

**Important:** Shared infrastructure alone should not automatically force two applications into the same migration group.

For example, multiple applications using the same monitoring platform may be migrated independently if connectivity and monitoring continuity are preserved.

### Migration group output

| Application | Related application | Evidence | Migration recommendation |
| :--- | :--- | :--- | :--- |
| `APP001` | `APP002` | Confirmed critical API dependency | Evaluate coordinated migration |
| `APP001` | `APP003` | Shared server | Assess infrastructure separation |
| `APP001` | `APP004` | Shared monitoring service | Validate monitoring connectivity |

### Deliverable
**Migration Group Recommendation Report**

Recommendations should be rule-based, explainable, and subject to architect review.

---

## 10. Phase 8: Connect the Analysis to Cloud Cost Estimation

This is how the dependency engine integrates with your broader project.

The dependency analysis produces:
1. Application component inventory
2. Server inventory
3. Shared infrastructure information
4. Dependency relationships
5. Migration constraints
6. Potential migration groups

The Cloud Cost Estimator then uses those outputs.

**Example**
Suppose `APP001` has:
* Two application servers
* One database server
* One shared integration server

The cost estimator should calculate:

**Dedicated infrastructure**
* Application server costs
* Database infrastructure costs

**Shared infrastructure**
* Allocated integration infrastructure cost

**Additional requirements**
* Networking
* Storage
* Backup
* Required connectivity

This avoids treating every associated shared server as dedicated to `APP001`.

### Deliverable
**Application Migration Assessment BOM**

This becomes an input to the existing deterministic sizing and pricing engine.

---

## 11. Recommended Technical Implementation

For your initial prototype, I would use the following stack.

| Component | Technology | Purpose |
| :--- | :--- | :--- |
| CSV/Excel processing | Python, pandas, openpyxl | Read inventory exports |
| Data validation | Python validation rules | Validate identifiers and relationships |
| Data storage | SQLite | Store normalized entities and evidence |
| Relationship analysis | NetworkX | Build and traverse dependency graph |
| Application decomposition | Python rule engine | Classify components |
| Visualization | HTML + JavaScript | Interactive dependency graph |
| Reporting | Excel | Export relationships, shared resources, risks |
| Cost integration | JSON | Supply validated infrastructure BOM |

This is a proposed prototype stack, not a confirmed enterprise deployment architecture.

For larger datasets, a relational database such as Azure SQL or PostgreSQL could replace SQLite.

---

## 12. Suggested Data Model

I recommend creating six primary tables.

### 1. Applications

| Field | Description |
| :--- | :--- |
| `application_id` | APM identifier |
| `application_name` | Business application |
| `environment` | Production, UAT, etc. |
| `disposition` | Migration strategy |

### 2. Application Services

| Field | Description |
| :--- | :--- |
| `service_id` | BSN identifier |
| `service_name` | Application service |
| `environment` | Service environment |

### 3. Infrastructure

| Field | Description |
| :--- | :--- |
| `resource_id` | Canonical infrastructure ID |
| `hostname` | Server hostname |
| `ip_address` | IP address |
| `os` | Operating system |
| `status` | Operational status |
| `cpu` | vCPU |
| `memory` | RAM |
| `storage` | Storage capacity |

### 4. Relationships

| Field | Description |
| :--- | :--- |
| `source_id` | Source entity |
| `target_id` | Target entity |
| `relationship_type` | Original and normalized relationship |
| `evidence_source` | File or system |
| `evidence_reference` | Source row/record |
| `validation_status` | Confirmed, inferred, unknown |

### 5. Components

| Field | Description |
| :--- | :--- |
| `component_id` | Component identifier |
| `application_id` | Parent application |
| `component_type` | Web, application, database, etc. |
| `technology` | Technology stack |
| `resource_id` | Supporting infrastructure |
| `validation_status` | Classification status |

### 6. Migration Groups

| Field | Description |
| :--- | :--- |
| `group_id` | Proposed migration group |
| `application_id` | Member application |
| `reason` | Dependency or shared-resource rationale |
| `evidence` | Supporting relationships |
| `review_status` | Proposed, reviewed, approved |

A separate evidence table is also advisable once individual relationships can have multiple supporting records.

---

## 13. Implementation Roadmap

I recommend building this in six increments.

| Phase | Activity | Deliverable |
| :--- | :--- | :--- |
| 1 | Profile and normalize all CSV/Excel files | Standardized application and infrastructure inventory |
| 2 | Build application-to-service-to-server resolver | Verified relationship mapping |
| 3 | Detect shared resources and related applications | Shared infrastructure report |
| 4 | Build dependency graph and decomposition rules | Interactive application dependency graph |
| 5 | Implement migration grouping and risk rules | Migration assessment report |
| 6 | Integrate with cloud cost estimator | Component-level infrastructure BOM |

### Suggested initial pilot

Start with **`APM0000001`: Sample Monitoring App**.

It is a useful test case because your previous analysis already identified:
* One application service
* Four operational production servers
* Historical retired servers with similar names
* Unknown database monitoring targets
* No identified direct application-to-application dependencies

This allows us to test whether the engine:
1. Reproduces known ServiceNow relationships.
2. Correctly distinguishes operational and retired servers.
3. Matches records across CMDB, Axonius, and RVTools.
4. Avoids inventing application dependencies.
5. Identifies missing monitoring-target information.
6. Produces an evidence-backed dependency report.

After that, test applications with known shared infrastructure, such as the Alpha or Beta examples.

---

## 14. What the Final Tool Should Look Like

I envision a simple interface:

**Application Dependency Explorer**

**Input:**
`Application ID: APM0000001`

**Results:**

| Section | Information displayed |
| :--- | :--- |
| **Application Overview** | Name, ID, environment |
| **Application Services** | Connected services |
| **Infrastructure** | Servers, VMs, OS, CPU, RAM |
| **Technical Components** | Web, application, database, integration |
| **Direct Dependencies** | Confirmed application dependencies |
| **Shared Resources** | Infrastructure used by other applications |
| **Indirect Associations** | Relationships discovered through graph traversal |
| **Migration Risks** | Shared infrastructure and dependency concerns |
| **Migration Groups** | Applications requiring coordinated assessment |
| **Evidence** | Source file, record and relationship type |

The interface should also provide:
* An interactive dependency graph.
* Filters for confirmed versus inferred relationships.
* A selectable dependency depth.
* Excel export of the findings.
* An application infrastructure BOM for cost estimation.

---

## 15. How We Should Start

I recommend **not building the entire dependency engine immediately.**

First, establish a reliable relationship dataset.

### First development milestone
Use these three files:
1. `VISUAL-GROUP.csv`
2. `BA_AS_Server_No_Filter==DO_NOT_RUN==.csv`
3. `cmdb_ci_server.csv`

Build a Python process that accepts an APM ID and returns:

```text
Application
  |
  +-- Application Services
  |
  +-- Servers
  |
  +-- Other Applications Sharing Servers
  |
  +-- Confirmed Dependencies
  |
  +-- Potential Dependencies
  |
  +-- Missing Relationship Evidence
```

Then incorporate Axonius and RVTools to enrich the infrastructure details.

This sequence keeps the relationship analysis separate from infrastructure enrichment, making incorrect joins easier to detect.

---

## Final Recommendation

Your project should have **two connected deterministic engines**:

### Engine 1: Application Dependency & Decomposition
**Input:** Application ID

**Output:**
* Application services
* Infrastructure mapping
* Component inventory
* Direct and indirect relationships
* Shared resources
* Potential migration groups
* Migration risks

### Engine 2: Cloud Migration Cost Estimation
**Input:** Validated component and infrastructure BOM

**Output:**
* Target infrastructure sizing
* Cloud pricing
* Shared infrastructure allocation
* Monthly and annual costs
* Potential savings

The overall workflow becomes:
**Application ID $\rightarrow$ Dependency Discovery $\rightarrow$ Application Decomposition $\rightarrow$ Migration Grouping $\rightarrow$ Infrastructure BOM $\rightarrow$ Cloud Sizing $\rightarrow$ Cost Estimation**

### My strongest recommendation
**Build and validate the relationship engine before introducing automated migration grouping.**

If application-to-server relationships are inaccurate, every downstream dependency, migration group, and cost estimate could be misleading.

The first milestone should therefore be a working prototype that can reproduce the known `APM0000001` relationships, identify shared resources, and explain every finding with traceable evidence.

Once that works, you will have a solid foundation for application decomposition, migration planning, and cloud cost estimation without requiring AI.