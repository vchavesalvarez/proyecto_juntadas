# Este tipo de archivos __init__ son una marca que usa Python para saber que 
# no es una carpeta común, sino un módulo desde donde importar código.

# La carpeta migrations/ de Django sirve para llevar el historial y control de versiones de la estructura de la base de datos a partir de los modelos de Python (en models/).
# Al modificar una clase en models.py, ejecutar python manage.py makemigrations, crea un archivo nuevo dentro de migrations/ con las instrucciones de ese cambio.
# Después ejecutar python manage.py migrate, hace que Django lea esos archivos para ejecutar los CREATE TABLE o ALTER TABLE en MySQL automáticamente.

# En este proyecto no se usa porque nosotros creamos las tablas directamente en SQL y hacemos las consultas directas
# Pero es necesaria la carpeta para que Django reconozca la estructura de la app