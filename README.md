# Co-Rider 🚗

An AI-powered car-sharing and cost-splitting platform designed to optimize routing and make shared travel seamless.

## Project Overview
Co-Rider is a comprehensive web application built to facilitate secure and efficient ride-sharing. Developed as a Final Year Project, it integrates smart routing logic, user verification, and admin management tools. 

## Features
* **AI-Powered Matching:** Intelligent routing and cost-splitting logic.
* **Progressive Web App (PWA):** Built-in support for a native app-like experience (`add_pwa.py`).
* **Secure Database Management:** Automated database setup and admin provisioning (`setup_db.py`, `make_admin.py`).
* **Identity Verification:** CNIC handling and validation (`purge_cnic.py`).

## Tech Stack
* **Backend:** Python (Flask/Web Framework)
* **Frontend:** HTML/CSS/JavaScript (Templates & Static assets)
* **Environment:** Virtual Environment (`venv`)

## How to Run Locally
1. Clone the repository.
2. Activate your virtual environment.
3. Run `python setup_db.py` to initialize the database.
4. Run `python app.py` to start the local server.