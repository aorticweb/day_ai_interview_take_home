"""Secret Santa gift exchange API.

Layering (dependencies point downward only):

    api      -> services -> domain
    db       -> Storage port (interfaces.py, models.py) + sqlalchemy/ implementation
    main.py  -> composition root: the only module that wires concrete
                implementations (SqlAlchemyStorage, BacktrackingAssigner)
                into the services.
"""
