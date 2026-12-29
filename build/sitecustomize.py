"""Parallelize independent compiler invocations without changing release flags."""
import os
if os.getenv("GRPC_RELEASE_BUILD") == "1":
    import setuptools
    from distutils.compilers.C.msvc import Compiler
    from concurrent.futures import ThreadPoolExecutor

    original = Compiler.compile
    def parallel(self, sources, *args, **kwargs):
        if not self.initialized:
            self.initialize()
        def compile_one(source):
            return original(self, [source], *args, **kwargs)
        with ThreadPoolExecutor(4) as pool:
            return [obj for result in pool.map(compile_one, sources) for obj in result]
    Compiler.compile = parallel
