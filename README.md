# Grabadora - transcripcion local

Este proyecto usa `faster-whisper` para pasar audios largos a texto desde tu propio computador.

## Usar con interfaz grafica

Abre esta carpeta y haz doble clic en:

```text
iniciar_app.bat
```

Tambien puedes abrirla desde PowerShell:

```powershell
.\iniciar_app.ps1
```

En la ventana puedes elegir uno o varios audios, escoger el modelo y empezar la transcripcion. Los resultados quedan como `.txt` y `.srt` en la carpeta de salida.

Desde la interfaz, el nombre de salida incluye el modelo y la hora para no mezclar pruebas. Ejemplo:

```text
clase.medium.20260523-160000.txt
clase.medium.20260523-160000.srt
```

## Preparar una vez

Desde PowerShell, entra a esta carpeta:

```powershell
cd "C:\Users\felipe\Desktop\Codex\ciencias\grabadora"
```

Crea y activa el entorno virtual:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Instala dependencias:

```powershell
python -m pip install -r requirements.txt
```

## Transcribir un audio

Pon tus audios en esta carpeta o en una subcarpeta como `audios`.

```powershell
python .\transcribir.py ".\audio.mp3"
```

O usa el lanzador de PowerShell:

```powershell
.\transcribir_audio.ps1 ".\audio.mp3"
```

Tambien puedes transcribir varios archivos:

```powershell
python .\transcribir.py ".\audios\*.mp3"
```

Los resultados quedan en `transcripciones`:

- `.txt`: texto con marcas de tiempo.
- `.srt`: subtitulos.

## Modelos recomendados

- `small`: rapido y razonable para empezar.
- `medium`: mejor precision, tarda mas.
- `large-v3`: mejor precision, recomendado si tienes buena GPU o mucha paciencia.

Ejemplo con mejor precision:

```powershell
python .\transcribir.py ".\audio.mp3" --model medium
```

Si tu computador tiene GPU NVIDIA con CUDA configurado:

```powershell
python .\transcribir.py ".\audio.mp3" --model medium --device cuda --compute-type float16
```

Para audios de 4 horas, es normal que tarde bastante. El archivo se va escribiendo mientras avanza la transcripcion.

La primera vez que uses un modelo, se descarga automaticamente. Despues queda guardado en cache.
