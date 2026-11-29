# Peripheral Battery Overlay

Небольшой индикатор Windows для клавиатуры Dark Project KD65A и наушников MCHOSE V9 PRO. Читает заряд через комплектные USB-приёмники 2,4 ГГц. Индикатор появляется в правом нижнем углу, когда заряд клавиатуры опускается ниже 30 %, а наушников — ниже 20 %.

<img width="333" height="148" alt="image" src="https://github.com/user-attachments/assets/e848658b-00dd-4636-a2ac-040806f2f0dd" />


## Запуск

Скачайте KD65Battery.exe из [последнего релиза](https://github.com/kttmv/peripheral-battery-overlay/releases/latest), сохраните в постоянную папку и запустите. В меню значка батареи возле часов доступны просмотр заряда обоих устройств, автозапуск и выход.

## Сборка

В Windows с Python 3.13 выполните команды из корня репозитория.

~~~powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m PyInstaller KD65Battery.spec
~~~

Готовый файл появится в dist/KD65Battery.exe.

