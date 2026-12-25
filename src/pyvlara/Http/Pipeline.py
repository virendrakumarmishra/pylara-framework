# pyvlara-framework/src/pyvlara/Http/Pipeline.py
from functools import reduce


class Pipeline:
    def __init__(self, app):
        self.app = app
        self._passable = None
        self._pipes = []

    def send(self, passable):
        self._passable = passable
        return self

    def through(self, pipes: list):
        self._pipes = pipes
        return self

    def then(self, destination):
        def carry(stack, pipe_cls):
            def next_layer(request):
                pipe = self.app.make(pipe_cls)
                return pipe.handle(request, stack)

            return next_layer

        pipeline = reduce(carry, reversed(self._pipes), destination)
        return pipeline(self._passable)