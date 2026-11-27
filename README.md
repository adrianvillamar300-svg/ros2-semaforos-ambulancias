# Red de Control Semafórico Inteligente con Prioridad para Ambulancias

**Proyecto 1 – Simulación de Sistemas Robóticos (ESPOL, FIMCP) · Grupo 3**

Simulación en **ROS 2 Jazzy** de un corredor vial (estilo Quito/Guayaquil) con **3 intersecciones**.
Cada intersección cuenta el tráfico de su avenida y de su calle transversal, reparte el tiempo de
verde según la demanda, negocia su ciclo con la intersección vecina y le abre el paso a las
ambulancias del ECU 911. Incluye un **visualizador 3D** para ver todo en acción.

**Integrantes**
- Barcia Matías Fabricio Jacob
- Rodríguez Espinosa Débora Salomé
- Villamar Vitorino Adrián David

---

## 1. Requisitos

| Requisito | Versión |
|---|---|
| Ubuntu | 24.04 LTS |
| ROS 2 | Jazzy (`ros-jazzy-desktop`) |
| Herramientas | `ros-dev-tools` (incluye `colcon`), `git`, `python3-pyqt5` |

> Si ya tienes ROS 2 Jazzy, salta al **paso 2**. Para ver la ventana 3D se necesita un escritorio
> gráfico (en VirtualBox/VMware funciona normal). Sin pantalla, usa `gui:=false` (ver sección 6).

### Paso 1 – Instalar ROS 2 Jazzy (solo si no está instalado)

```bash
sudo apt install software-properties-common curl git -y
sudo add-apt-repository universe -y
sudo apt update

export ROS_APT_SOURCE_VERSION=$(curl -s https://api.github.com/repos/ros-infrastructure/ros-apt-source/releases/latest | grep -F "tag_name" | awk -F\" '{print $4}')
curl -L -o /tmp/ros2-apt-source.deb "https://github.com/ros-infrastructure/ros-apt-source/releases/download/${ROS_APT_SOURCE_VERSION}/ros2-apt-source_${ROS_APT_SOURCE_VERSION}.$(. /etc/os-release && echo ${UBUNTU_CODENAME:-${VERSION_CODENAME}})_all.deb"
sudo dpkg -i /tmp/ros2-apt-source.deb

sudo apt update
sudo apt install ros-jazzy-desktop ros-dev-tools python3-pyqt5 -y
```

## 2. Descargar y compilar

```bash
source /opt/ros/jazzy/setup.bash
git clone https://github.com/adrianvillamar300-svg/ros2-semaforos-ambulancias.git ~/traffic_ws
cd ~/traffic_ws
colcon build --symlink-install
source install/setup.bash
```

Al terminar debe decir `Summary: 2 packages finished`. Si ya existe `~/traffic_ws`, clona en otro
nombre (por ejemplo `~/traffic_ws2`) y usa esa carpeta en los comandos siguientes.

> **Importante:** cada terminal nueva necesita `source ~/traffic_ws/install/setup.bash`
> (y `source /opt/ros/jazzy/setup.bash`).

## 3. Ejecutar la simulación

**Terminal 1 – sistema completo + ventana 3D**
```bash
cd ~/traffic_ws
source install/setup.bash
ros2 launch traffic_control corridor.launch.py
```

**Terminal 2 – ambulancia ECU 911**
```bash
cd ~/traffic_ws
source install/setup.bash
ros2 run traffic_control ambulance_client
```

Variantes de la ambulancia (opcionales):

```bash
# Recorre la avenida en sentido contrario
ros2 run traffic_control ambulance_client --ros-args -p direction:=SUR-NORTE

# Cruza por una calle transversal (INT_2)
ros2 run traffic_control ambulance_client --ros-args -p direction:=ESTE-OESTE

# Demo continua: una ambulancia tras otra por vías distintas (Ctrl+C para parar)
ros2 run traffic_control ambulance_client --ros-args -p demo:=true
```

Opciones del launch: `gui:=false` (sin ventana) y `theme:=day` (modo día).

## 4. Qué se debe ver

- **Ventana 3D** con el corredor: carros, buses y taxis, semáforos que cambian de luz y un panel por
  intersección con el conteo de vehículos de la **avenida** y de la **calle**, su nivel
  (BAJA / MEDIA / ALTA) y los segundos de verde asignados.
- **Barras de color** en cada acceso: rojo = debe detenerse, verde = puede avanzar.
- **Terminal 1**: mensajes como
  `[INT_2] Ciclo 60 s | avenida 5 veh (BAJA) -> verde 19 s | calle 24 veh (ALTA) -> verde 41 s`.
- **Al lanzar la ambulancia**: aparece en el mapa con sirena, un banner rojo muestra el tiempo
  restante de prioridad y las intersecciones le abren el paso una tras otra.

**Controles de la ventana:** rueda = zoom · arrastrar = mover · `1`/`2`/`3` = acercar a una
intersección · `0` = vista general · `A` = seguir a la ambulancia · `N` = día/noche ·
`F` = pantalla completa.

## 5. Cómo comprobar los 4 conceptos de ROS 2

Con la simulación corriendo, en una terminal nueva (con `source install/setup.bash`):

**Tópicos con mensaje personalizado**
```bash
ros2 topic list
ros2 topic echo /vehicle_count        # VehicleCount: conteo por avenida y por calle
ros2 topic echo /INT_2/light_state    # LightState: fase actual del semáforo
```

**Servicios (negociación de ciclo entre intersecciones)**
```bash
ros2 service list | grep negotiate
# Propuesta muy lejana: la rechaza y devuelve una contraoferta
ros2 service call /INT_2/negotiate_cycle traffic_interfaces/srv/NegotiateCycle "{requester_id: 'TEST', proposed_cycle_time: 200}"
# Propuesta cercana: la acepta
ros2 service call /INT_2/negotiate_cycle traffic_interfaces/srv/NegotiateCycle "{requester_id: 'TEST', proposed_cycle_time: 55}"
```

**Parámetros dinámicos (se cambian en vivo)**
```bash
ros2 param list /vision_1
ros2 param set /vision_1 high_threshold 30        # aceptado
ros2 param set /vision_1 medium_threshold 40      # RECHAZADO (medium debe ser menor que high)
ros2 param set /controller_2 max_cycle_diff 5     # la negociación se vuelve más estricta
ros2 param set /controller_2 min_green 12         # verde mínimo del semáforo
```

**Acciones (prioridad para ambulancias con feedback)**
```bash
ros2 action list
ros2 action send_goal --feedback /INT_2/emergency_priority traffic_interfaces/action/EmergencyPriority "{intersection_id: 'INT_2', direction: 'ESTE-OESTE', duration_sec: 10}"
# Duración fuera de rango: la acción es rechazada
ros2 action send_goal /INT_2/emergency_priority traffic_interfaces/action/EmergencyPriority "{intersection_id: 'INT_2', direction: 'X', duration_sec: 500}"
```

**Grafo de nodos**
```bash
rqt_graph
```

## 6. Solución de problemas

| Problema | Solución |
|---|---|
| `Package 'traffic_control' not found` | Falta `source ~/traffic_ws/install/setup.bash` en esa terminal. |
| El `colcon build` falla o hay errores raros | Compila desde una terminal limpia: `cd ~/traffic_ws && rm -rf build install log && source /opt/ros/jazzy/setup.bash && colcon build --symlink-install`. |
| No abre la ventana 3D | Ejecuta con `gui:=false` y usa solo las terminales (secciones 3 y 5). Comprueba que `python3-pyqt5` esté instalado. |
| La ventana va lenta en una máquina virtual | Usa `theme:=day`, reduce el tamaño de la ventana o ciérrala con `gui:=false`. |
| La ambulancia dice "Servidor no disponible" | Espera unos segundos a que el launch termine de arrancar y vuelve a lanzarla. |

## 7. Estructura del proyecto

```
traffic_ws/
├── README.md
└── src/
    ├── traffic_interfaces/              # Interfaces personalizadas
    │   ├── msg/VehicleCount.msg         # Conteo por avenida y por calle
    │   ├── msg/LightState.msg           # Estado del semáforo
    │   ├── srv/NegotiateCycle.srv       # Negociación de ciclo
    │   └── action/EmergencyPriority.action
    └── traffic_control/                 # Nodos (Python)
        ├── launch/corridor.launch.py
        └── traffic_control/
            ├── vision_node.py           # Cámara simulada de cada intersección
            ├── traffic_light_controller.py   # Semáforo inteligente + servicio
            ├── emergency_action_server.py    # Servidor de la acción de prioridad
            ├── ambulance_client.py      # Cliente: ambulancia ECU 911
            ├── corridor_visualizer.py   # Nodo del visualizador
            └── city_scene.py            # Escena 3D (PyQt5)
```

## 8. Nodos, tópicos, servicios y acciones

| Concepto | Nombre | Tipo / uso |
|---|---|---|
| Tópico | `/vehicle_count` | `VehicleCount`: lo publican `vision_1..3` y lo reciben los controladores |
| Tópico | `/INT_X/light_state` | `LightState`: fase del semáforo (alimenta el visualizador) |
| Tópico | `/INT_X/priority_override` | `std_msgs/String`: fuerza una vía a verde durante una emergencia |
| Servicio | `/INT_X/negotiate_cycle` | `NegotiateCycle`: cada intersección propone su ciclo a la vecina |
| Acción | `/INT_X/emergency_priority` | `EmergencyPriority`: prioridad con feedback del tiempo restante |
| Parámetros | `medium_threshold`, `high_threshold` | umbrales de congestión (`vision_N`) |
| Parámetros | `max_cycle_diff`, `min_green`, `max_green`, `gap_out` | semáforo (`controller_N`) |
| Parámetros | `max_duration` | duración máxima de prioridad (`emergency_N`) |

### Cómo decide el semáforo

1. Cada cámara mide por separado la **avenida** y la **calle** y las clasifica en BAJA, MEDIA o ALTA
   según los umbrales.
2. El ciclo y el verde se reparten con pesos 1, 2 y 4 (BAJA, MEDIA, ALTA): la vía más cargada recibe
   más verde.
3. Si una vía queda libre y la otra tiene vehículos esperando, se **corta el verde** y se cede el paso.
4. Las intersecciones vecinas **negocian** su ciclo por servicio (aceptan si la diferencia es menor
   o igual a `max_cycle_diff`) y aplican el ciclo acordado.
5. Ante una ambulancia, la acción **fuerza la vía solicitada a verde** y reporta el tiempo restante
   de prioridad como *feedback*.

## 9. Notas y limitaciones

- La **visión artificial es simulada**: cada nodo `vision_N` genera conteos que varían solos. Cumple
  el mismo rol que una cámara real y podría reemplazarse por un detector de vehículos.
- El movimiento de la ambulancia en la ventana es ilustrativo: se sincroniza con las solicitudes de
  prioridad que recibe cada intersección.
