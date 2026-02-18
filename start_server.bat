cd /d C:\Users\impan\inventory_project
call venv314\Scripts\activate
waitress-serve --host 0.0.0.0 --port 8000 inventory_project.wsgi:application
pause
