# Red de Control Semafórico Inteligente con Prioridad para Ambulancias

**Proyecto 1 – Simulación de Sistemas Robóticos (ESPOL, FIMCP) · Grupo 3**

Simulación en **ROS 2 Jazzy** de un corredor vial (estilo Quito/Guayaquil) con **3 intersecciones**.
Cada intersección cuenta el tráfico de su avenida y de su calle transversal, reparte el tiempo de
verde según la demanda, negocia su ciclo con la intersección vecina y le abre el paso a las
ambulancias del ECU 911. Incluye un **visualizador 3D**, **métricas** que comparan el tiempo de la
ambulancia con y sin prioridad, y un nodo de **visión con OpenCV** que cuenta vehículos de un video.

**Integrantes**
- Barcia Matías Fabricio Jacob
- Rodríguez Espinosa Débora Salomé
- Villamar Vitorino Adrián David

---

## Inicio rápido (si ya tiene ROS 2 Jazzy)

```bash
source /opt/ros/jazzy/setup.bash
git clone https://github.com/adrianvillamar300-svg/ros2-semaforos-ambulancias.git ~/traffic_ws
cd ~/traffic_ws
sudo apt install -y python3-pyqt5 python3-opencv python3-numpy python3-pytest
colcon build --symlink-install
source install/setup.bash
ros2 launch traffic_control corridor.launch.py
```

En **otra terminal**:

```bash
cd ~/traffic_ws && source install/setup.bash
ros2 run traffic_control ambulance_client
```

Aparece la ventana 3D y la ambulancia pasa pidiendo prioridad. El resto del documento explica
cada paso, cómo comprobar los 4 conceptos de ROS 2, las métricas y las pruebas.

---

## 1. Requisitos

| Requisito | Versión |
|---|---|
| Ubuntu | 24.04 LTS |
| ROS 2 | Jazzy (`ros-jazzy-desktop`) |
| Herramientas | `ros-dev-tools` (incluye `colcon`), `git` |
| Python | `python3-pyqt5`, `python3-opencv`, `python3-numpy`, `python3-pytest` |
| Máquina virtual (recomendado) | 4-8 GB de RAM, 2-4 núcleos, 30 GB de disco, escritorio gráfico e internet |

> Para ver la ventana 3D se necesita un escritorio gráfico (en VirtualBox/VMware funciona normal).
> Sin pantalla, use `gui:=false` (ver sección 4).

### Paso 1 – Instalar ROS 2 Jazzy (solo si no está instalado)

```bash
sudo apt install software-properties-common curl git -y
sudo add-apt-repository universe -y
sudo apt update

export ROS_APT_SOURCE_VERSION=$(curl -s https://api.github.com/repos/ros-infrastructure/ros-apt-source/releases/latest | grep -F "tag_name" | awk -F\" '{print $4}')
curl -L -o /tmp/ros2-apt-source.deb "https://github.com/ros-infrastructure/ros-apt-source/releases/download/${ROS_APT_SOURCE_VERSION}/ros2-apt-source_${ROS_APT_SOURCE_VERSION}.$(. /etc/os-release && echo ${UBUNTU_CODENAME:-${VERSION_CODENAME}})_all.deb"
sudo dpkg -i /tmp/ros2-apt-source.deb

sudo apt update
sudo apt install ros-jazzy-desktop ros-dev-tools -y
sudo apt install python3-pyqt5 python3-opencv python3-numpy python3-pytest -y
```

## 2. Descargar y compilar

```bash
source /opt/ros/jazzy/setup.bash
git clone https://github.com/adrianvillamar300-svg/ros2-semaforos-ambulancias.git ~/traffic_ws
cd ~/traffic_ws
colcon build --symlink-install
source install/setup.bash
```

Al terminar debe decir `Summary: 2 packages finished`. Si ya existe `~/traffic_ws`, clone en otro
nombre (por ejemplo `~/traffic_ws2`) y use esa carpeta en los comandos siguientes.

> **Importante:** cada terminal nueva necesita `source /opt/ros/jazzy/setup.bash` y
> `source ~/traffic_ws/install/setup.bash`.

### 2.1 Qué hace cada comando

| Comando | Para qué sirve |
|---|---|
| `source /opt/ros/jazzy/setup.bash` | Activa ROS 2 en esa terminal. Sin esto no existen los comandos `ros2`. |
| `colcon build --symlink-install` | Compila los 2 paquetes: `traffic_interfaces` genera el código de mensajes, servicio y acción; `traffic_control` instala los nodos Python. Con `--symlink-install`, cambiar un `.py` o el `.yaml` no exige recompilar. |
| `source install/setup.bash` | Activa este proyecto en la terminal para que ROS lo encuentre. |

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

### 3.1 Mapa de terminales

Se usan hasta 4 terminales a la vez. En **todas** se ejecuta primero `source /opt/ros/jazzy/setup.bash`
y `source ~/traffic_ws/install/setup.bash`.

| Terminal | Comando | Para qué sirve | Obligatoria |
|---|---|---|---|
| **T1** | `ros2 launch traffic_control corridor.launch.py` | Lanza todo el sistema y la ventana 3D | Sí |
| **T2** | `ros2 run traffic_control ambulance_client` | Lanza la ambulancia ECU 911 | Sí |
| **T3** | `ros2 topic echo /traffic_metrics` | Muestra las métricas en vivo (sección 6) | No |
| **T4** | Comandos de la sección 7 | Demostrar tópicos, servicios, parámetros y acciones | No |

### 3.2 Nodos que lanza el launch

| Cantidad | Nodo | Qué hace |
|---|---|---|
| 3 | `vision_1`, `vision_2`, `vision_3` | Cámara de cada intersección (simulada, o con OpenCV en INT_1 si `real_vision:=true`) |
| 3 | `controller_1`, `controller_2`, `controller_3` | Semáforo inteligente: reparte el verde, corta el verde y negocia el ciclo |
| 3 | `emergency_1`, `emergency_2`, `emergency_3` | Servidor de la acción de prioridad para ambulancias |
| 1 | `metrics_node` | Métricas con y sin prioridad |
| 1 | `corridor_visualizer` | Ventana 3D (solo si `gui:=true`) |

La ambulancia (`ambulance_client`) no la lanza el launch: se ejecuta aparte en la T2.

## 4. Opciones del launch

| Argumento | Valor por defecto | Para qué sirve |
|---|---|---|
| `gui` | `true` | `false` = sin ventana 3D (solo terminales) |
| `theme` | `night` | `day` = modo día (más liviano en máquinas virtuales) |
| `metrics` | `true` | `false` = no lanza el nodo de métricas |
| `params_file` | `config/params.yaml` | Otro YAML con los parámetros de todos los nodos |
| `real_vision` | `false` | `true` = INT_1 cuenta vehículos de un video con OpenCV |
| `video_path` | *(vacío)* | Video para `real_vision` (vacío = cámara 0) |

Ejemplo: `ros2 launch traffic_control corridor.launch.py gui:=false theme:=day`

## 5. Qué se debe ver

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

## 6. Métricas: ambulancia con y sin prioridad

El nodo `metrics_node` (se lanza solo con el launch) escucha `/INT_X/light_state` y, cada vez que una
intersección activa la emergencia, registra un evento.

| Campo | Significado |
|---|---|
| `sin_prioridad_s` | **Estimación** de cuánto habría esperado la ambulancia si el semáforo hubiera seguido su ciclo normal (se calcula con la fase observada justo antes de la emergencia). |
| `con_prioridad_s` | Latencia real entre el último mensaje normal y el primer mensaje de emergencia. |
| `ahorro_s` | `sin_prioridad_s − con_prioridad_s`. |
| `costo_cruce_s` | Cuánto tiempo la vía transversal quedó en rojo por dar paso a la ambulancia. |

**Cómo obtenerlas** (con la simulación corriendo en la Terminal 1):

```bash
# Terminal 2: varias ambulancias seguidas (déjelo 3 a 5 minutos y cierre con Ctrl+C)
ros2 run traffic_control ambulance_client --ros-args -p demo:=true

# Terminal 3: ver cada evento en vivo
ros2 topic echo /traffic_metrics
```

Cada intersección registra su evento **cuando termina su prioridad**, no al empezar. El log de la
Terminal 1 muestra líneas como:

```
[INT_2] via main: sin prioridad X s, con prioridad 0.1 s, ahorro X s, cruce bloqueado Y s | ACUMULADO (n eventos): ...
```

Resultados guardados en `/tmp/traffic_metrics.csv`. Resumen de promedios:

```bash
python3 - <<'EOF'
import csv
rows = list(csv.DictReader(open('/tmp/traffic_metrics.csv')))
n = len(rows)
f = lambda k: sum(float(r[k]) for r in rows) / n
print(f"eventos: {n}")
print(f"sin prioridad (prom): {f('sin_prioridad_s'):.1f} s")
print(f"con prioridad (prom): {f('con_prioridad_s'):.2f} s")
print(f"ahorro (prom):        {f('ahorro_s'):.1f} s")
print(f"cruce bloqueado (prom): {f('costo_cruce_s'):.1f} s")
EOF
```

## 7. Cómo comprobar los 4 conceptos de ROS 2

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
ros2 param get /controller_2 min_green               # viene de config/params.yaml
ros2 param set /vision_1 high_threshold 30           # aceptado
ros2 param set /vision_1 medium_threshold 40         # RECHAZADO (medium debe ser menor que high)
ros2 param set /controller_2 max_cycle_diff 5        # la negociación se vuelve más estricta
ros2 param set /controller_2 min_green 12            # verde mínimo del semáforo
ros2 param set /controller_2 gap_other_min 6         # corte de verde: vehículos que debe tener la otra vía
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

## 8. Pruebas automáticas

```bash
cd ~/traffic_ws/src/traffic_control
python3 -m pytest test -v
```

Resultado esperado: todas pasan (la prueba de OpenCV tarda unos 15–25 s). Cubren:

- **Máquina de fases:** secuencia cíclica, nunca dos verdes a la vez, amarillo y todo-rojo entre verdes.
- **Reparto de verde:** límites de ciclo, `min_green`/`max_green`, más verde a la vía más cargada.
- **Corte de verde (gap-out):** cuándo corta y cuándo no.
- **Métricas:** estimación de espera sin prioridad.
- **Contador OpenCV:** error medio menor a 3 vehículos contra un video sintético con verdad conocida.
- **Estilo del código:** `flake8` y `pep257`.

## 9. Visión con OpenCV (cámara real)

Por defecto cada `vision_N` simula la cámara. Para usar visión real en INT_1:

```bash
# 1) Generar un video de prueba (calles sintéticas con tráfico variable)
python3 ~/traffic_ws/src/traffic_control/tools/make_demo_video.py /tmp/demo.avi

# 2) Lanzar con INT_1 usando el video (INT_2 e INT_3 siguen simuladas)
cd ~/traffic_ws && source install/setup.bash
ros2 launch traffic_control corridor.launch.py real_vision:=true video_path:=/tmp/demo.avi
```

Sin `video_path` usa la cámara 0. Los primeros segundos no publica porque calibra el fondo.
Para ver las zonas y el conteo en una ventana, ponga `show_debug: true` en la sección `vision_1` de
`config/params.yaml` y recompile (`colcon build --symlink-install`).

**Cómo funciona:** el fondo se calcula como la mediana de varios cuadros; cada cuadro se compara con
ese fondo, se buscan contornos en la zona de la avenida y en la de la calle, y los contornos grandes
se reparten por área (`car_area`). Se publica el mismo mensaje `VehicleCount`, así que el resto del
sistema no cambia. Con un video real hay que ajustar `main_roi`, `cross_roi` y `car_area` en
`params.yaml`.

## 10. Parámetros (`config/params.yaml`)

El launch carga este archivo automáticamente. Cambiar un valor no requiere tocar el código; basta
con relanzar (con `--symlink-install` no hace falta recompilar).

| Nodo | Parámetros |
|---|---|
| `vision_N` | `medium_threshold`, `high_threshold`, `max_vehicles`, `publish_rate` |
| `vision_1` (OpenCV) | `car_area`, `min_area`, `bg_frames`, `bg_stride`, `smoothing`, `process_fps`, `main_roi`, `cross_roi`, `show_debug` |
| `controller_N` | `max_cycle_diff`, `negotiation_period`, `min_green`, `max_green`, `gap_out`, `gap_mine_max`, `gap_other_min` |
| `emergency_N` | `max_duration` (valor por defecto del servidor) |
| `metrics_node` | `csv_path` |

Para usar otro archivo: `ros2 launch traffic_control corridor.launch.py params_file:=/ruta/mi.yaml`

## 11. Solución de problemas

| Problema | Solución |
|---|---|
| `Package 'traffic_control' not found` | Falta `source ~/traffic_ws/install/setup.bash` en esa terminal. |
| El `colcon build` falla o hay errores raros | Compile desde una terminal limpia: `cd ~/traffic_ws && rm -rf build install log && source /opt/ros/jazzy/setup.bash && colcon build --symlink-install`. |
| No abre la ventana 3D | Ejecute con `gui:=false` y use solo las terminales. Compruebe que `python3-pyqt5` esté instalado. |
| La ventana va lenta en una máquina virtual | Use `theme:=day`, reduzca el tamaño de la ventana o ciérrela con `gui:=false`. |
| La ambulancia dice "Servidor no disponible" | Espere unos segundos a que el launch termine de arrancar y vuelva a lanzarla. |
| `/tmp/traffic_metrics.csv` solo tiene el encabezado | Aún no termina ninguna prioridad. Espere ~30 s tras lanzar la ambulancia. |
| `No se pudo abrir la fuente de video` | Revise la ruta de `video_path` o genere `/tmp/demo.avi` (sección 9). |
| `ModuleNotFoundError: cv2` | `sudo apt install python3-opencv`. |
| `pytest` no encuentra `traffic_control` | Use `python3 -m pytest` desde `src/traffic_control`. |

## 12. Estructura del proyecto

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
        ├── config/params.yaml           # Parámetros de todos los nodos
        ├── launch/corridor.launch.py
        ├── test/                        # Pruebas con pytest
        ├── tools/make_demo_video.py     # Video sintético para la visión
        └── traffic_control/
            ├── vision_node.py           # Cámara simulada de cada intersección
            ├── opencv_vision_node.py    # Cámara real: cuenta vehículos de un video
            ├── vehicle_counter.py       # Algoritmo de conteo (OpenCV, sin ROS)
            ├── traffic_light_controller.py   # Semáforo inteligente + servicio
            ├── signal_logic.py          # Lógica del semáforo (sin ROS, probada)
            ├── emergency_action_server.py    # Servidor de la acción de prioridad
            ├── ambulance_client.py      # Cliente: ambulancia ECU 911
            ├── metrics_node.py          # Métricas con/sin prioridad
            ├── metrics_logic.py         # Cálculo de la espera sin prioridad
            ├── corridor_visualizer.py   # Nodo del visualizador
            └── city_scene.py            # Escena 3D (PyQt5)
```

### 12.1 Detalle de los archivos

**Paquete `traffic_interfaces`** (tipo CMake, sin lógica: solo define el formato de los datos)

| Archivo | Qué contiene |
|---|---|
| `msg/VehicleCount.msg` | Mensaje: conteo por avenida y por calle con su nivel (BAJA/MEDIA/ALTA) |
| `msg/LightState.msg` | Mensaje: colores del semáforo, tiempo restante de fase, ciclo y bandera de emergencia |
| `srv/NegotiateCycle.srv` | Servicio: petición (`requester_id`, `proposed_cycle_time`) y respuesta (`accepted`, `agreed_cycle_time`, `message`) |
| `action/EmergencyPriority.action` | Acción: goal (intersección, dirección, duración), result (éxito, mensaje) y feedback (tiempo restante, estado) |
| `CMakeLists.txt` | Receta de compilación; `rosidl_generate_interfaces` convierte los 4 archivos anteriores en código usable |
| `package.xml` | Ficha del paquete: nombre, versión, licencia y dependencias |

**Paquete `traffic_control`** (tipo Python)

| Archivo | Qué hace |
|---|---|
| `package.xml` | Ficha del paquete y dependencias (`rclpy`, `traffic_interfaces`, PyQt5, OpenCV) |
| `setup.py` | Registra los 7 ejecutables (`entry_points`) para usarlos con `ros2 run`, e instala `launch/` y `config/` |
| `setup.cfg` | Indica dónde se instalan los ejecutables |
| `resource/traffic_control` | Archivo vacío que ROS usa para reconocer el paquete |
| `config/params.yaml` | Parámetros de todos los nodos en un solo lugar |
| `launch/corridor.launch.py` | Lanza los 11 nodos; define 6 argumentos y las intersecciones vecinas (INT_1→INT_2→INT_3) |
| `test/test_signal_logic.py` | Fases, reparto de verde y corte de verde |
| `test/test_metrics_logic.py` | Espera estimada sin prioridad |
| `test/test_vehicle_counter.py` | Error del contador OpenCV contra un video con verdad conocida |
| `test/test_flake8.py`, `test_pep257.py`, `test_copyright.py` | Estilo del código y licencia |
| `tools/make_demo_video.py` | Genera el video sintético para probar la visión |

**Raíz del repositorio:** `.gitignore` evita subir `build/`, `install/`, `log/`, `__pycache__/` y `*.pyc`
(archivos que se generan al compilar). `LICENSE` (Apache-2.0) está dentro de cada paquete.

> `signal_logic.py`, `metrics_logic.py` y `vehicle_counter.py` están separados de ROS a propósito,
> para poder probarlos con `pytest` sin levantar nodos.

## 13. Nodos, tópicos, servicios y acciones

| Concepto | Nombre | Tipo / uso |
|---|---|---|
| Tópico | `/vehicle_count` | `VehicleCount`: lo publican `vision_1..3` y lo reciben los controladores |
| Tópico | `/INT_X/light_state` | `LightState`: fase del semáforo (alimenta el visualizador y las métricas) |
| Tópico | `/INT_X/priority_override` | `std_msgs/String`: fuerza una vía a verde durante una emergencia |
| Tópico | `/traffic_metrics` | `std_msgs/String` (JSON): un evento por cada prioridad terminada |
| Servicio | `/INT_X/negotiate_cycle` | `NegotiateCycle`: cada intersección propone su ciclo a la vecina |
| Acción | `/INT_X/emergency_priority` | `EmergencyPriority`: prioridad con feedback del tiempo restante |

### Flujo de datos

```
vision_N ──/vehicle_count──▶ controller_N ──/INT_N/light_state──▶ visualizador
(tópico)                         ▲   │                       └──▶ metrics_node
                                 │   └── servicio negotiate_cycle ──▶ controller vecino
                                 │
               /INT_N/priority_override
                                 ▲
ambulance_client ══acción══▶ emergency_N
   (cliente)    ◀═feedback═   (servidor)
```

### Cómo decide el semáforo

1. Cada cámara mide por separado la **avenida** y la **calle** y las clasifica en BAJA, MEDIA o ALTA
   según los umbrales.
2. El ciclo y el verde se reparten con pesos 1, 2 y 4 (BAJA, MEDIA, ALTA): la vía más cargada recibe
   más verde (entre `min_green` y `max_green`).
3. Si una vía queda libre y la otra tiene vehículos esperando, se **corta el verde** y se cede el paso.
4. Las intersecciones vecinas **negocian** su ciclo por servicio (aceptan si la diferencia es menor
   o igual a `max_cycle_diff`) y aplican el ciclo acordado.
5. Ante una ambulancia, la acción **fuerza la vía solicitada a verde** y reporta el tiempo restante
   de prioridad como *feedback*.

## 14. Notas y limitaciones

- Por defecto la **visión artificial es simulada**: cada nodo `vision_N` genera conteos que varían
  solos. El nodo `opencv_vision_node` cuenta vehículos de un video real o sintético, pero su
  precisión depende de ajustar las zonas (`main_roi`, `cross_roi`) y `car_area`; en tráfico muy
  denso tiende a sobrecontar.
- Los carros del visualizador 3D son ilustrativos: se dibujan según los conteos recibidos.
- El movimiento de la ambulancia en la ventana es aproximado: se sincroniza con las solicitudes de
  prioridad que recibe cada intersección.
- El valor `sin_prioridad_s` de las métricas es una **estimación** a partir de la fase del semáforo
  previa a la emergencia, no una simulación paralela.
- Al activar la prioridad, la vía pedida pasa directo a verde, sin amarillo ni todo-rojo previos
- Al activar la prioridad, si la vía solicitada está en rojo, el semáforo transiciona por amarillo (1.25 s) antes de abrir el verde para la ambulancia.
- Solo hay un corredor lineal de 3 intersecciones y no hay resolución de conflictos entre dos
  ambulancias simultáneas: el servidor rechaza un segundo goal si ya hay uno activo.
