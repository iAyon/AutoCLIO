# AutoClioDS (`CLIO Data`) — Internal Sandbox Testing Guide

**Live Mock-Up Sandbox Link:** **[https://hrpjjwa3wf.us-east-1.awsapprunner.com](https://hrpjjwa3wf.us-east-1.awsapprunner.com)**  
**Platform Label:** `AutoClioDS` — *CLIO Data*  
**Tester / Audience:** Ray & the Columbia Library research team *(shared strictly for internal feedback — not for broad promotion to general patrons yet)*

---

## 1. What Is Inside This Platform?

Columbia’s datasets are scattered across CLIO, Redivis, Subject Libguides, and public websites. **AutoClioDS** (*CLIO Data*) brings **14 sample datasets** and **8 Columbia Libguides** into one plain-English search portal so we can test how researchers discover resources and get routed to the right access instructions.

> ⚠️ **Important Note Before Testing:** This mock-up runs on curated sample records and simulated AI/database outputs to illustrate *intended capabilities*. The back end has **not** yet been connected to or validated against live CLIO, Redivis, or Springshare systems.

On the screen, you will see:
1. **Top Summary Counters:** Total indexed sample datasets, curated Libguides, and restricted datasets.
2. **Search Box & Quick Sample Buttons:** Type a natural-language question (or click any starter chip).
3. **Search Results Panel (Left):** Shows the best matching dataset or guide, step-by-step **How to Access & Navigate** instructions, and `👍 Helpful` / `👎` buttons.
4. **Knowledge Graph Visualizer (Right):** An interactive network map showing how **Datasets** (purple), **Libguides** (blue), **Platforms** (yellow), **Specialists** (pink), and **Programs** (green) connect. *(Drag dots around or scroll to zoom.)*
5. **Student / Admin Switch (Top-Right):** Lets you switch between the researcher search view and the read-only **Admin Portal** table of loaded records. *(Adding or deleting records is password-protected on the live sandbox.)*

---

## 2. How to Test AutoClioDS (4 Simple Steps)

### Step A: Search Using Everyday Patron Questions
Type a question in plain English (even informal phrasing or typos) and click **Search Graph**. Try these examples:

| Sample Query to Type | What You Should Expect to See |
| :--- | :--- |
| **`I need L2 voter registration records`** | Returns **L2 Micro-Level Election Voter Data** on **Redivis** with an orange **RESTRICTED ACCESS** alert explaining it is excluded from regular CLIO search, naming **Jeremiah & Ashley (CPRC / CUIT)**, and showing a **Request Access on Redivis ↗** button. |
| **`medical bio-stats books in R`** | Matches **Data Analysis Tools Guide** (`Libguide`) pointing to Rafael A. Irizarry’s biostatistics books for Medical Campus R users, with a **View Columbia Libguide ↗** button. |
| **`I want election data for 2024 India Lok Sabha`** | Returns the **Open Access** **Election Commission of India (ECI) & Lok Sabha Electoral Dataset** (omitted from CLIO) with a direct external link. |
| **`hospital inpatient cost data`** | Returns **HCUP Healthcare Cost and Utilization Project** (`Restricted` on Redivis) and directs you to custodian **Jeremiah**. |

### Step B: Check the "How to Access & Navigate" Box
Inside the top result card, verify whether the instructions match what a Columbia patron actually needs:
* **Orange Box (`Restricted`):** Warns that CLIO search hides it, lists Data Use Agreement (DUA) steps, and names the custodian.
* **Blue/Green Box (`Columbia-Licensed` or `Open Access`):** Gives the direct link (and shows **`965DataGate`** if it is a licensed CLIO catalog collection).
* **Libguide Box:** Links straight to the relevant Columbia Libguide page.
* **"No Direct Catalog Match" Referral Box (Out-of-Scope Queries):** If your question asks about something not yet indexed in the 22-node sample catalog (for example, ProQuest TDM Studio, Elsevier API tokens, SimaPro/ecoinvent, or Artnet), the app flags **Low Confidence** and routes you to **Columbia Research Data Services (RDS)** instead of pretending an unrelated dataset is a high match.

### Step C: Try the `👍 Helpful` / `👎` Feedback Buttons
1. Run any search and click **`👍 Helpful`** (or **`👎`**) on the top match card.
2. Notice the counter updates immediately. Human votes nudge close search matches by at most `±4%`, acting as a controlled tie-breaker so popular unrelated datasets cannot override relevant queries.

### Step D: Explore the Visual Map & Catalog Tables
* Drag nodes on the right-hand **Knowledge Graph Visualizer** to check the links between Libguides, datasets, platforms, specialists, and academic programs.
* Switch to **Admin Portal** (top-right) $\rightarrow$ **Datasets Catalog** / **Libguides Catalog** to inspect the sample entries loaded in this mock-up.

---

## 3. What Is Still a Mock / Demo Right Now?

Please keep these intentional prototype placeholders in mind (no need to file bugs on these):
* **Curated sample catalog only:** Not yet connected to live CLIO MARC feeds, live Redivis APIs, or live Springshare LibGuides.
* **"AI Synthesis & Guidelines" button:** Displays a canned sample summary rather than calling live GPT-4 or Llama 3.
* **Language dropdown:** Selecting Spanish/Portuguese/French/Chinese/German does not auto-translate queries yet.
* **Neptune Cypher Workbench (in Admin Portal):** Displays static sample query results rather than running live queries against AWS Neptune.
* **Temporary votes:** Sandbox `Helpful` / `👎` votes reset whenever the cloud container restarts or redeploys.
* **Admin editing locked:** Write/delete controls in the Admin Portal require an internal key so external testers cannot alter the demo data.

---

## 4. How to Report Errors or Feedback (For Ray & Library Team)

When testing real patron questions from the Columbia Libraries Data Club doc or your own examples, please note any confusing results or errors with:
1. **Exact text you typed** in the search box.
2. **What AutoClioDS returned vs. what you expected** (e.g., wrong dataset ranked #1, wrong custodian name, or missing access guidance).
3. **Any error message or broken link** if a button failed.
4. **Device & browser** used (e.g., *Mac / Chrome*).

Please share feedback internally with **Ray, Ayon, and Tian** so we can log improvements ahead of the next phase.
