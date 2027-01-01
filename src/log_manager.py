# Autorka: Anastasiia Liashenko
# AI: části vytvořené s AI jsou popsány v doc/documentation.md, kapitola 6.2.
from datetime import datetime
class Log:
    def __init__(self, path_value, process_name="main"):
        self.path_value = path_value
        self.process_name = process_name
        self.error = None
        self._file_name = None
        try:
            self._file_name = open(path_value, "a", encoding="utf-8")
        except OSError as error:
            self.error = str(error)
    def write_entry(self, event, text=""):
        if self._file_name is None:
            return
        time_value = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        line = "%s | %s | %s | %s\n" % (
            time_value, self.process_name, event, str(text).replace("\n", " ")
        )
        try:
            self._file_name.write(line)
            self._file_name.flush()
        except OSError as error:
            self.error = str(error)
    def close(self):
        if self._file_name is not None:
            try:
                self._file_name.close()
            except OSError:
                pass
            self._file_name = None
