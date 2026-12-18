"""Lazy adapter prevents server imports from loading Qt."""
def ask_save_filename(*args, **kwargs):
    from src.core.dialog_helper import ask_save_filename as ask
    return ask(*args, **kwargs)
