# roles.json vs roles_candidate.json

Market share = O*NET job postings asking for the skill. ESCO = number of essential ESCO skills mapped to it.

## Network Engineer (network_engineer) - existing role
O*NET 15-1241.00 | ESCO: ICT network engineer

| Skill | Old weight | New weight | Market share | ESCO | Sources |
|---|---|---|---|---|---|
| Security Operations | 0.75 | 1.0 (core) | 24% | 2 | onet + esco |
| Networking & Routing | 1.0 | 0.99 (core) | 15% | 4 | onet + esco |
| Cloud Platforms | 0.5 | 0.77 | 25% | 1 | onet + esco (evidence only) |
| Software Design & Debugging | - | 0.75 | - | 3 | esco |
| Python | - | 0.71 | 21% | - | onet |
| DevOps, Containers & Automation | 0.4 | 0.63 | 14% | - | onet |
| Linux & Shell Scripting | 0.45 | 0.6 | 12% | - | onet |
| Virtualization | 0.35 | removed | - | - | old only |
- ESCO weak evidence for mobile_development (1 essential, 5 optional): mobile operating systems, Objective-C (optional), iOS (optional)

## Systems Administrator (sysadmin) - existing role
O*NET 15-1244.00 | ESCO: ICT system administrator

| Skill | Old weight | New weight | Market share | ESCO | Sources |
|---|---|---|---|---|---|
| System Administration & Troubleshooting | - | 1.0 (core) | - | 7 | esco |
| Linux & Shell Scripting | 0.8 | 0.77 (core) | 38% | - | onet |
| Windows Server & Active Directory | 0.9 | 0.76 | 38% | - | onet |
| Backup & Recovery | 0.7 | 0.67 | - | 2 | esco |
| Cloud Platforms | 0.4 | 0.63 | 22% | - | onet |
| Security Operations | - | 0.54 | 12% | 1 | onet + esco (evidence only) |
| Python | - | 0.53 | 11% | - | onet |
| SQL | - | 0.51 | 8% | - | onet |
| Virtualization | 0.8 | removed | - | - | old only |
| Networking | 0.55 | removed | - | - | old only |
- ESCO weak evidence for software_testing (1 essential, 1 optional): quality assurance methodologies, execute integration testing (optional)

## Database Administrator (dba) - existing role
O*NET 15-1242.00 | ESCO: database administrator

| Skill | Old weight | New weight | Market share | ESCO | Sources |
|---|---|---|---|---|---|
| Databases | 1.0 | 1.0 (core) | 46% | 9 | onet + esco |
| SQL | 0.95 | 0.69 (core) | 66% | 1 | onet + esco (evidence only) |
| Backup & Recovery | 0.45 | 0.68 | - | 3 | esco |
| Data Engineering & Big Data | - | 0.68 | 63% | 1 | onet + esco (evidence only) |
| System Administration & Troubleshooting | - | 0.61 | - | 2 | esco |
| Cloud Platforms | 0.35 | 0.61 | 47% | - | onet |
| Python | - | 0.59 | 42% | - | onet |
| Data Analysis & Visualization | - | 0.5 | 20% | 1 | onet + esco (evidence only) |
| Linux Administration | 0.4 | removed | - | - | old only |

## AI / ML Engineer (ai_ml) - existing role
O*NET 15-1221.00 | ESCO: ICT intelligent systems designer

| Skill | Old weight | New weight | Market share | ESCO | Sources |
|---|---|---|---|---|---|
| Python | 1.0 | 1.0 (core) | 66% | - | onet |
| Machine Learning | 0.95 | 0.91 (core) | 55% | 2 | onet + esco (evidence only) |
| Cloud Platforms | 0.35 | 0.89 | 51% | - | onet |
| DevOps, Containers & Automation | - | 0.89 | 51% | - | onet |
| Data Engineering & Big Data | 0.45 | 0.67 | 22% | - | onet |
| SQL | - | 0.66 | 20% | - | onet |
| C, C++ & C# | - | 0.65 | 18% | - | onet |
| Generative AI & LLMs | 0.8 | 0.63 | 16% | - | onet |
| Statistics | 0.65 | removed | - | - | old only |
- ESCO weak evidence for databases (3 essential, 0 optional): database development tools, manage database, design database scheme
- ESCO weak evidence for backend_development (2 essential, 1 optional): design application interfaces, web programming, PHP (optional)
- ESCO weak evidence for html_css (1 essential, 0 optional): use markup languages

## Cybersecurity Analyst (cybersecurity) - existing role
O*NET 15-1212.00 | ESCO: ICT security administrator

| Skill | Old weight | New weight | Market share | ESCO | Sources |
|---|---|---|---|---|---|
| Security Operations | 1.0 | 1.0 (core) | 36% | 5 | onet + esco |
| System Administration & Troubleshooting | - | 0.6 (core) | - | 2 | esco |
| Cloud Platforms | 0.5 | 0.57 | 22% | - | onet |
| Linux & Shell Scripting | 0.45 | 0.54 | 18% | - | onet |
| Databases | - | 0.5 | - | 2 | esco |
| Python | 0.4 | 0.5 | 12% | - | onet |
| Windows Server & Active Directory | - | 0.47 | 8% | - | onet |
| Networking | 0.7 | removed | - | - | old only |
- ESCO weak evidence for software_testing (1 essential, 1 optional): quality assurance methodologies, execute software tests (optional)
- ESCO weak evidence for backup (1 essential, 2 optional): system backup best practice, perform backups (optional), lead disaster recovery exercises (optional)

## DevOps / Cloud Engineer (devops_cloud) - existing role
O*NET 15-1299.08 | ESCO: ICT system architect, ICT system administrator

| Skill | Old weight | New weight | Market share | ESCO | Sources |
|---|---|---|---|---|---|
| Cloud Platforms | 1.0 | 1.0 (core) | 52% | - | onet |
| DevOps, Containers & Automation | 0.95 | 0.98 (core) | 50% | - | onet |
| Python | 0.45 | 0.8 | 31% | - | onet |
| Linux & Shell Scripting | 0.7 | 0.71 | 21% | - | onet |
| Windows Server & Active Directory | - | 0.65 | 14% | - | onet |
| Git & Version Control | - | 0.63 | 13% | - | onet |
| SQL | - | 0.62 | 12% | - | onet |
| Java | - | 0.61 | 11% | - | onet |
| Networking | 0.4 | removed | - | - | old only |
- ESCO weak evidence for databases (2 essential, 1 optional): manage database, database development tools, design database scheme (optional)
- ESCO weak evidence for html_css (1 essential, 0 optional): use markup languages
- ESCO weak evidence for backend_development (1 essential, 1 optional): web programming, PHP (optional)
- ESCO weak evidence for system_administration (7 essential, 0 optional): hardware components, support ICT system users, administer ICT system
- ESCO weak evidence for backup (2 essential, 1 optional): perform backups, implement ICT recovery system, ICT recovery techniques (optional)
- ESCO weak evidence for software_testing (1 essential, 1 optional): quality assurance methodologies, execute integration testing (optional)
- ESCO weak evidence for cybersecurity (1 essential, 1 optional): manage system security, information security strategy (optional)

## Data Analyst (data_analyst) - existing role
O*NET 15-2051.01 | ESCO: data analyst

| Skill | Old weight | New weight | Market share | ESCO | Sources |
|---|---|---|---|---|---|
| Data Analysis & Visualization | 1.0 | 1.0 (core) | 46% | 7 | onet + esco |
| Statistics & R | 0.75 | 0.71 (core) | 14% | 3 | onet + esco |
| SQL | 0.95 | 0.59 | 35% | 1 | onet + esco (evidence only) |
| Data Engineering & Big Data | 0.35 | 0.57 | - | 4 | esco |
| Python | 0.55 | 0.51 | 20% | - | onet |
| Cloud Platforms | - | 0.49 | 16% | - | onet |
| Machine Learning | - | 0.49 | - | 2 | esco |

## Backend Developer (backend_developer) - existing role
O*NET 15-1252.00 | ESCO: software developer

| Skill | Old weight | New weight | Market share | ESCO | Sources |
|---|---|---|---|---|---|
| Software Design & Debugging | - | 1.0 (core) | - | 5 | esco |
| Cloud Platforms | 0.35 | 0.83 (core) | 40% | - | onet |
| DevOps, Containers & Automation | 0.45 | 0.78 | 35% | - | onet |
| Python | 0.8 | 0.73 | 29% | - | onet |
| Backend & REST APIs | 1.0 | 0.71 | 27% | - | onet |
| JavaScript & TypeScript | - | 0.7 | 26% | - | onet |
| C, C++ & C# | - | 0.69 | 26% | - | onet |
| Java | - | 0.69 | 25% | - | onet |
| Databases & SQL | 0.75 | removed | - | - | old only |
- ESCO weak evidence for version_control (1 essential, 0 optional): tools for software configuration management

## Data Scientist (data_scientist) - NEW role
O*NET 15-2051.00 | ESCO: data scientist

| Skill | Old weight | New weight | Market share | ESCO | Sources |
|---|---|---|---|---|---|
| Data Analysis & Visualization | - | 1.0 (core) | 48% | 7 | onet + esco |
| Statistics & R | - | 0.8 (core) | 43% | 2 | onet + esco |
| Data Engineering & Big Data | - | 0.79 | 20% | 4 | onet + esco |
| Machine Learning | - | 0.73 | 27% | 2 | onet + esco |
| Python | - | 0.69 | 66% | - | onet |
| SQL | - | 0.63 | 51% | 1 | onet + esco (evidence only) |
| Cloud Platforms | - | 0.53 | 28% | - | onet |
- ESCO weak evidence for databases (1 essential, 0 optional): design database scheme

## Data Engineer (data_engineer) - NEW role
O*NET 15-1243.00 | ESCO: data warehouse designer

| Skill | Old weight | New weight | Market share | ESCO | Sources |
|---|---|---|---|---|---|
| Cloud Platforms | - | 1.0 (core) | 36% | - | onet |
| SQL | - | 0.9 (core) | 29% | 1 | onet + esco (evidence only) |
| Data Analysis & Visualization | - | 0.87 | 26% | - | onet |
| Python | - | 0.8 | 21% | - | onet |
| Data Engineering & Big Data | - | 0.78 | 20% | 2 | onet + esco (evidence only) |
- ESCO weak evidence for databases (8 essential, 7 optional): database, database development tools, create database diagrams
- ESCO weak evidence for backend_development (1 essential, 1 optional): web programming, PHP (optional)
- ESCO weak evidence for html_css (1 essential, 0 optional): use markup languages
- ESCO weak evidence for software_engineering (1 essential, 0 optional): create software design

## Frontend Developer (frontend_developer) - NEW role
O*NET 15-1254.00 | ESCO: user interface developer

| Skill | Old weight | New weight | Market share | ESCO | Sources |
|---|---|---|---|---|---|
| HTML & CSS | - | 1.0 (core) | 58% | 2 | onet + esco |
| JavaScript & TypeScript | - | 0.77 (core) | 63% | - | onet |
| Software Design & Debugging | - | 0.76 | - | 3 | esco |
| Backend & REST APIs | - | 0.73 | 55% | 1 | onet + esco (evidence only) |
| Frontend Frameworks | - | 0.73 | 54% | - | onet |
| UI Design Tools | - | 0.72 | - | 5 | esco |
| Cloud Platforms | - | 0.65 | 39% | - | onet |
| DevOps, Containers & Automation | - | 0.62 | 34% | - | onet |
- ESCO weak evidence for ux_design (1 essential, 2 optional): utilise methodologies for user centered design, human-computer interaction (optional), software interaction design (optional)

## Mobile Developer (mobile_developer) - NEW role
O*NET 15-1252.00 | ESCO: mobile application developer

| Skill | Old weight | New weight | Market share | ESCO | Sources |
|---|---|---|---|---|---|
| Mobile Development | - | 1.0 (core) | - | 1 | manual |
| Software Design & Debugging | - | 1.0 (core) | - | 5 | esco |
| Cloud Platforms | - | 0.83 | 40% | - | onet |
| DevOps, Containers & Automation | - | 0.78 | 35% | - | onet |
| Python | - | 0.73 | 29% | - | onet |
| Backend & REST APIs | - | 0.71 | 27% | - | onet |
| JavaScript & TypeScript | - | 0.7 | 26% | - | onet |
| C, C++ & C# | - | 0.69 | 26% | - | onet |
- ESCO weak evidence for version_control (1 essential, 0 optional): tools for software configuration management

## Software Tester (software_tester) - NEW role
O*NET 15-1253.00 | ESCO: software tester

| Skill | Old weight | New weight | Market share | ESCO | Sources |
|---|---|---|---|---|---|
| Software Testing & Automation | - | 1.0 (core) | 47% | 7 | onet + esco |
| Python | - | 0.54 (core) | 26% | - | onet |
| Agile & Jira | - | 0.52 | 22% | - | onet |
| SQL | - | 0.5 | 19% | - | onet |
| Java | - | 0.5 | 18% | - | onet |
| DevOps, Containers & Automation | - | 0.49 | 16% | - | onet |
| Cloud Platforms | - | 0.49 | 15% | - | onet |
| Git & Version Control | - | 0.48 | 14% | - | onet |
- ESCO weak evidence for software_engineering (1 essential, 3 optional): software architecture models, debug software (optional), conduct ICT code review (optional)

## UI/UX Designer (ui_ux_designer) - NEW role
O*NET 15-1255.00 | ESCO: user interface designer, user experience analyst

| Skill | Old weight | New weight | Market share | ESCO | Sources |
|---|---|---|---|---|---|
| UI Design Tools | - | 1.0 (core) | 53% | 6 | onet + esco |
| UX Design | - | 0.82 (core) | - | 14 | esco |
| HTML & CSS | - | 0.75 | 34% | 2 | onet + esco |
| JavaScript & TypeScript | - | 0.51 | 23% | - | onet |
| Frontend Frameworks | - | 0.48 | 16% | - | onet |
- ESCO weak evidence for backend_development (1 essential, 1 optional): web programming, PHP (optional)
- ESCO weak evidence for data_analysis (1 essential, 1 optional): report analysis results, visual presentation techniques (optional)
