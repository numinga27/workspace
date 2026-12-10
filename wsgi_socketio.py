"""Запуск приложения с SocketIO для видеозвонков."""
from app import create_app

app = create_app()

# Получаем socketio из app
socketio = app.extensions.get('socketio')

if __name__ == '__main__':
    if socketio:
        socketio.run(app, host='0.0.0.0', port=8000, debug=False, allow_unsafe_werkzeug=True)
    else:
        print("⚠️ SocketIO не найден")
