from PyQt6.QtWidgets import QApplication, QMessageBox

def show_json_error(file_path, details, open_file):
    app = QApplication.instance()
    if app is not None:
        parent_win = app.activeWindow()
        msg_box = QMessageBox(parent_win)
        msg_box.setIcon(QMessageBox.Icon.Critical)
        msg_box.setWindowTitle("Ошибка синтаксиса JSON")
        msg_box.setText(details)

        btn_open = msg_box.addButton("Открыть", QMessageBox.ButtonRole.ActionRole)
        msg_box.addButton("ОК", QMessageBox.ButtonRole.AcceptRole)
        msg_box.exec()

        if msg_box.clickedButton() == btn_open:
            open_file(file_path)
