# BHU-SETU Demo Login Credentials
> DEMO DATA ONLY — Not real government records.

## Quick Start (one per role)
| Role               | Email                              | Password   |
|--------------------|------------------------------------|------------|
| Admin              | rajinder.bedi@bhusetu-demo.in      | Admin@1001 |
| District Collector | amarjit.sandhu@bhusetu-demo.in     | DC@2001    |
| Revenue Officer    | balwinder.sodhi@bhusetu-demo.in    | RO@3001    |
| Surveyor           | lakhwinder.rana@bhusetu-demo.in    | SV@4001    |
| Citizen            | amandeep.dh@bhusetu-demo.in        | Cit@5001   |

## Admins (5)
| Name                    | Email                              | Password   |
|-------------------------|------------------------------------|------------|
| Rajinder Singh Bedi     | rajinder.bedi@bhusetu-demo.in      | Admin@1001 |
| Priya Sharma            | priya.sharma@bhusetu-demo.in       | Admin@1002 |
| Kuldeep Verma           | kuldeep.verma@bhusetu-demo.in      | Admin@1003 |
| Manpreet Kaur Dhaliwal  | manpreet.dhali@bhusetu-demo.in     | Admin@1004 |
| Sukhwinder Gill         | sukhwinder.gill@bhusetu-demo.in    | Admin@1005 |

## District Collectors (5)
| Name                    | Email                              | Password   |
|-------------------------|------------------------------------|------------|
| Amarjit Singh Sandhu    | amarjit.sandhu@bhusetu-demo.in     | DC@2001    |
| Gurpreet Kaur Bains     | gurpreet.bains@bhusetu-demo.in     | DC@2002    |
| Harjinder Pal Singh     | harjinder.pal@bhusetu-demo.in      | DC@2003    |
| Navneet Kaur Cheema     | navneet.cheema@bhusetu-demo.in     | DC@2004    |
| Paramjit Singh Grewal   | paramjit.grewal@bhusetu-demo.in    | DC@2005    |

## Revenue Officers (5)
| Name                    | Email                              | Password   |
|-------------------------|------------------------------------|------------|
| Balwinder Singh Sodhi   | balwinder.sodhi@bhusetu-demo.in    | RO@3001    |
| Daljit Kaur Sidhu       | daljit.sidhu@bhusetu-demo.in       | RO@3002    |
| Harpinder Singh Mann    | harpinder.mann@bhusetu-demo.in     | RO@3003    |
| Jaswant Singh Dhillon   | jaswant.dhillon@bhusetu-demo.in    | RO@3004    |
| Kiranjot Kaur Bajwa     | kiranjot.bajwa@bhusetu-demo.in     | RO@3005    |

## Surveyors (10)
| Name                    | Email                              | Password   |
|-------------------------|------------------------------------|------------|
| Lakhwinder Singh Rana   | lakhwinder.rana@bhusetu-demo.in    | SV@4001    |
| Manjit Kaur Bhullar     | manjit.bhullar@bhusetu-demo.in     | SV@4002    |
| Narinder Singh Atwal    | narinder.atwal@bhusetu-demo.in     | SV@4003    |
| Parminder Kaur Sekhon   | parminder.sekhon@bhusetu-demo.in   | SV@4004    |
| Ranjit Singh Toor       | ranjit.toor@bhusetu-demo.in        | SV@4005    |
| Sarabjit Singh Kalsi    | sarabjit.kalsi@bhusetu-demo.in     | SV@4006    |
| Tejinder Kaur Pannu     | tejinder.pannu@bhusetu-demo.in     | SV@4007    |
| Upinder Singh Chawla    | upinder.chawla@bhusetu-demo.in     | SV@4008    |
| Varinder Singh Basra    | varinder.basra@bhusetu-demo.in     | SV@4009    |
| Waryam Singh Deol       | waryam.deol@bhusetu-demo.in        | SV@4010    |

## Citizens (20)
| Name                    | Email                              | Password   |
|-------------------------|------------------------------------|------------|
| Amandeep Singh Dhaliwal | amandeep.dh@bhusetu-demo.in        | Cit@5001   |
| Baljinder Kaur Randhawa | baljinder.ran@bhusetu-demo.in      | Cit@5002   |
| Charanjit Singh Maan    | charanjit.maan@bhusetu-demo.in     | Cit@5003   |
| Dalbir Kaur Gill        | dalbir.gill@bhusetu-demo.in        | Cit@5004   |
| Ekjot Singh Natt        | ekjot.natt@bhusetu-demo.in         | Cit@5005   |
| Fatehvir Kaur Sahota    | fatehvir.sahota@bhusetu-demo.in    | Cit@5006   |
| Gurveer Singh Hayer     | gurveer.hayer@bhusetu-demo.in      | Cit@5007   |
| Harleen Kaur Tiwana     | harleen.tiwana@bhusetu-demo.in     | Cit@5008   |
| Inderpal Singh Uppal    | inderpal.uppal@bhusetu-demo.in     | Cit@5009   |
| Jagdeep Kaur Bhinder    | jagdeep.bhinder@bhusetu-demo.in    | Cit@5010   |
| Kulwant Singh Phull     | kulwant.phull@bhusetu-demo.in      | Cit@5011   |
| Loveleen Kaur Khosla    | loveleen.khosla@bhusetu-demo.in    | Cit@5012   |
| Mandeep Singh Bhogal    | mandeep.bhogal@bhusetu-demo.in     | Cit@5013   |
| Navjot Singh Sangha     | navjot.sangha@bhusetu-demo.in      | Cit@5014   |
| Onkar Kaur Kalra        | onkar.kalra@bhusetu-demo.in        | Cit@5015   |
| Prabhjot Singh Sagoo    | prabhjot.sagoo@bhusetu-demo.in     | Cit@5016   |
| Ramandeep Kaur Walia    | ramandeep.walia@bhusetu-demo.in    | Cit@5017   |
| Simranjit Singh Buttar  | simranjit.buttar@bhusetu-demo.in   | Cit@5018   |
| Taranjit Kaur Nagra     | taranjit.nagra@bhusetu-demo.in     | Cit@5019   |
| Udayvir Singh Kang      | udayvir.kang@bhusetu-demo.in       | Cit@5020   |

## Commands
```powershell
# Seed
cd backend ; .\venv\Scripts\python.exe manage.py seed_demo_data
# Verify
.\venv\Scripts\python.exe manage.py seed_demo_data --verify
# Clean demo data
.\venv\Scripts\python.exe manage.py seed_demo_data --clean
# Start backend
.\venv\Scripts\python.exe manage.py runserver 8000
# Start frontend (separate terminal)
cd ..\frontend ; npm run dev
```
Frontend: http://localhost:3000  |  API: http://localhost:8000/api/
