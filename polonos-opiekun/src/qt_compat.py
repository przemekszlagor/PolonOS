"""
Qt6 (PySide6) compatibility layer for PolonOS Opiekun.
Uses PySide6 natively as primary framework; seamlessly bridges PyQt6 to PySide6
namespace if running in an offline environment where only python3-pyqt6 is installed.
"""
import sys

QT_BACKEND = "PySide6"

try:
    import PySide6
    from PySide6 import QtCore, QtGui, QtWidgets, QtNetwork
except ImportError:
    import PyQt6 as PySide6
    from PyQt6 import QtCore, QtGui, QtWidgets, QtNetwork

    QT_BACKEND = "PyQt6"

    # Provide PySide6-compatible Signal, Slot, Property aliases on QtCore
    if not hasattr(QtCore, "Signal"):
        QtCore.Signal = QtCore.pyqtSignal
    if not hasattr(QtCore, "Slot"):
        QtCore.Slot = QtCore.pyqtSlot
    if not hasattr(QtCore, "Property"):
        QtCore.Property = QtCore.pyqtProperty

    # Convenience top-level Qt enum aliases used in PySide6
    for _enum_group in (
        QtCore.Qt.AlignmentFlag,
        QtCore.Qt.WindowType,
        QtCore.Qt.ItemDataRole,
        QtCore.Qt.ItemFlag,
        QtCore.Qt.CheckState,
        QtCore.Qt.Orientation,
        QtCore.Qt.CursorShape,
        QtCore.Qt.PenStyle,
        QtCore.Qt.BrushStyle,
        QtCore.Qt.AspectRatioMode,
        QtCore.Qt.TransformationMode,
        QtCore.Qt.FocusPolicy,
        QtCore.Qt.ScrollBarPolicy,
        QtCore.Qt.TextInteractionFlag,
        QtCore.Qt.ContextMenuPolicy,
    ):
        for _name in dir(_enum_group):
            if not _name.startswith("_") and not hasattr(QtCore.Qt, _name):
                try:
                    setattr(QtCore.Qt, _name, getattr(_enum_group, _name))
                except Exception:
                    pass

    # Register module aliases so `from PySide6.QtWidgets import ...` works everywhere
    sys.modules["PySide6"] = PySide6
    sys.modules["PySide6.QtCore"] = QtCore
    sys.modules["PySide6.QtGui"] = QtGui
    sys.modules["PySide6.QtWidgets"] = QtWidgets
    sys.modules["PySide6.QtNetwork"] = QtNetwork
