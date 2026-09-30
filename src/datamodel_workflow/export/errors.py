"""An authenticated reader still needs an explicit destination write grant."""


class ExportWriteDenied(RuntimeError):
    pass
