"""
Mixin class to provide hooks for Carp to serialize and deserialize
objects

Default implementation uses JSON
"""


class Serializable:
    registry = {}
    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        # Use the fully qualified name (module + class name) as the key
        # to avoid collisions between classes with the same name in
        # different modules.
        qualified_name = f"{cls.__module__}.{cls.__qualname__}"
        Serializable.registry[qualified_name] = cls
        # Also keep the bare name for backwards compatibility
        Serializable.registry[cls.__name__] = cls

    def serialize(self):
        from .json_serializer import JsonSerializer
        # defaults to JsonSerializer
        serializer_type = getattr(self, 'serializer', None) or JsonSerializer
        try:
            return serializer_type().serialize(self)
        except Exception as e:
            print(f"[serializable] failed to serialize {self}")
            return None    

