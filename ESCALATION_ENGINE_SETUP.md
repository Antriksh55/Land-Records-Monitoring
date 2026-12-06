# BHU-SETU Escalation Engine — Setup Guide

## Commands

```powershell
# Normal run (processes all types)
cd backend
.\venv\Scripts\python.exe manage.py check_overdue_cases

# Dry run (no DB changes, no notifications)
.\venv\Scripts\python.exe manage.py check_overdue_cases --dry-run

# Single type only
.\venv\Scripts\python.exe manage.py check_overdue_cases --type mutation
.\venv\Scripts\python.exe manage.py check_overdue_cases --type dispute
.\venv\Scripts\python.exe manage.py check_overdue_cases --type survey

# Via PowerShell runner (logs to backend/logs/escalation_engine.log)
powershell.exe -ExecutionPolicy Bypass -File scripts\run_escalation_engine.ps1
powershell.exe -ExecutionPolicy Bypass -File scripts\run_escalation_engine.ps1 -DryRun
```

## Windows Task Scheduler — Step-by-Step

### Step 1: Open Task Scheduler
Press Win+R → type `taskschd.msc` → Enter

### Step 2: Create Task
Right-click **Task Scheduler Library** → **Create Task** (NOT Create Basic Task)

### Step 3: General Tab
- Name: `BHU-SETU Escalation Engine`
- Description: `Checks overdue cases and escalates — BHU-SETU Land Governance`
- Run whether user is logged on or not: ✓
- Run with highest privileges: ✓

### Step 4: Triggers Tab
Click **New**:
- Begin the task: **On a schedule**
- Settings: **Daily**
- Start: today's date at 00:00
- Advanced settings:
  - ✓ Repeat task every: **5 minutes**
  - For a duration of: **Indefinitely**
  - ✓ Enabled
- Click OK

### Step 5: Actions Tab
Click **New**:
- Action: **Start a program**
- Program/script:
  `C:\Users\pc\Desktop\DjangoProject\backend\venv\Scripts\python.exe`
- Add arguments:
  `manage.py check_overdue_cases`
- Start in:
  `C:\Users\pc\Desktop\DjangoProject\backend`
- Click OK

**OR use the PowerShell runner (recommended — adds locking and logging):**
- Program/script: `powershell.exe`
- Add arguments:
  `-ExecutionPolicy Bypass -File "C:\Users\pc\Desktop\DjangoProject\scripts\run_escalation_engine.ps1"`
- Start in: `C:\Users\pc\Desktop\DjangoProject\backend`

### Step 6: Conditions Tab
- Uncheck "Start the task only if the computer is on AC power" (for laptops)

### Step 7: Settings Tab
- ✓ Allow task to be run on demand
- If the task is already running: **Do not start a new instance**
- ✓ Run task as soon as possible after a scheduled start is missed

### Step 8: Save
Click OK. Enter your Windows password when prompted.

### Step 9: Test manually
Right-click the task → **Run** → Check task history

### Step 10: View logs
```powershell
Get-Content "C:\Users\pc\Desktop\DjangoProject\backend\logs\escalation_engine.log" -Tail 50
```

### Step 11: Disable safely
Right-click task → **Disable**

## API Endpoints

| Endpoint | Method | Access | Description |
|---|---|---|---|
| `/api/escalations/` | GET | Officer/Admin | List escalation history |
| `/api/escalations/summary/` | GET | Officer/Admin | Overdue counts + recent events |
| `/api/escalations/overdue/` | GET | Officer/Admin | All overdue applications |
| `/api/escalations/policies/` | GET | All authenticated | View deadline policies |
| `/api/escalations/policies/` | POST | Admin only | Update a policy |
| `/api/escalations/scheduler-health/` | GET | Officer/Admin | Last scheduler runs |
| `/api/escalations/history/<app_id>/` | GET | Authenticated | Per-app escalation history |

## Default Deadline Policies

| Policy Key | Default Days |
|---|---|
| `mutation_initial_review_days` | 7 |
| `dispute_preliminary_review_days` | 5 |
| `survey_assignment_days` | 5 |
| `survey_report_submission_days` | 7 |
| `document_verification_days` | 3 |
| `reminder_before_deadline_days` | 2 |
| `escalation_threshold_days` | 3 |

Update via API:
```bash
POST /api/escalations/policies/
{ "policy_key": "mutation_initial_review_days", "value_days": 14 }
```

## Log File
`backend/logs/escalation_engine.log`
