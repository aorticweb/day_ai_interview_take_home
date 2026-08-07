"""Application services: orchestrate domain logic and storage behind the API.

SecretSantaService is injected with its collaborators via the Protocol
interfaces (``db.interfaces.Storage``, ``domain.assigner.interface.Assigner``)
by the composition root (``main.py``); it needs no interface of its own.
"""
