# Sistema de Gestión de Eventos Universitarios

# Descripción
Este proyecto busca facilitar la organización y administración de eventos universitarios mediante un sistema que permita gestionar actividades, inscripciones y asistencia de los participantes.

# Objetivo
Desarrollar un sistema que centralice la información de los eventos universitarios, facilitando su consulta y gestión por parte de participantes, organizadores y administradores.

# Actores

**Participante**: busca eventos, consulta sus detalles y realiza inscripciones.

**Organizador**: crea, modifica, elimina y cancela eventos, consulta estadísticas y registra la asistencia.

**Administrador**: gestiona usuarios, eventos, categorías y consulta estadísticas.

# Funcionalidades principales
**Gestión de eventos universitarios.**

**Consulta y búsqueda de eventos.**

**Inscripción de participantes.**

**Validación de cupos disponibles.**

**Gestión de categorías.**

**Registro de asistencia.**

**Consulta de estadísticas.**

# Modelos del sistema
**Diagrama de casos de uso.**

**Diagrama de clases.**

**Diagrama entidad-relación.**

# Instalación y ejecución

**1. Crear y activar el entorno virtual:**
```bash
python -m venv venv
source venv/bin/activate
```

**2. Instalar las dependencias:**
```bash
pip install -r requirements.txt
```

**3. Crear la base de datos y los roles con sus permisos:**
```bash
python manage.py migrate
python manage.py crear_roles
```

**4. Crear una cuenta y levantar el servidor:**
```bash
python manage.py createsuperuser
python manage.py runserver
```

# Roles y permisos
**El sistema tiene tres roles: Participante, Organizador y Administrador. El comando `crear_roles` los crea y les asigna sus permisos de Django.**

| Rol | Puede |
|---|---|
| **Participante** | Ver eventos, inscribirse y cancelar sus inscripciones |
| **Organizador** | Crear, editar, cancelar y eliminar sus eventos, ver inscritos y registrar asistencia |
| **Administrador** | Todo lo anterior, más gestionar usuarios, roles, categorías y lugares |

**Quien se registra queda automáticamente como Participante. Los demás roles los asigna un administrador desde Usuarios → Roles.**

**Para ver el menú, cada cuenta debe pertenecer a un rol, incluido el superusuario.**

# Herramientas
**Python: lenguaje de programación utilizado para desarrollar la lógica del sistema.**

**Django: framework de Python utilizado para desarrollar la aplicación web y gestionar sus funcionalidades.**

**SQLite: sistema de base de datos para almacenar la información de los usuarios, eventos, categorías, lugares e inscripciones.**

**HTML: utilizado para estructurar las páginas de la aplicación.**

**CSS: utilizado para definir los estilos y la apariencia visual del sistema.**

**Bootstrap: framework CSS que facilita la creación de una interfaz adaptable y ordenada.**

**GitHub: herramienta para gestionar las versiones del proyecto, compartir el código y coordinar el trabajo entre los integrantes del equipo.**

# Estado del proyecto
**El proyecto se encuentra en desarrollo (Avance 3). Están implementados el inicio de sesión, el registro, la gestión de usuarios y roles con permisos, la recuperación de contraseña, la gestión de eventos, categorías y lugares, la búsqueda con filtros y paginación, las inscripciones y su cancelación, y el registro de asistencia con estadísticas.**

# Integrantes
**Ivonne Cancino**

**Catalina Figueroa**

**Katalina Rojas**

**Karin Zuñiga**