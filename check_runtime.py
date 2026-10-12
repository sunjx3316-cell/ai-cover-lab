"""Fail before opening the UI if native PyTorch dependencies cannot load."""
import argparse
import json
import sys


def check(gpu=False):
    import lab_env
    import torch
    import torchaudio
    import torchvision
    from native_runtime import module_path

    portable = (lab_env.ROOT / 'runtime/python/python.exe').is_file()
    if portable and (lab_env.ROOT / 'RUNTIME-FIX.json').is_file():
        if torch.__version__ != '2.4.1+cu124':
            raise RuntimeError('Incomplete runtime update: expected torch 2.4.1+cu124.')
        if torchaudio.__version__ != '2.4.1+cu124' or torchvision.__version__ != '0.19.1+cu124':
            raise RuntimeError('Mismatched torch/torchaudio/torchvision versions.')
    loaded = {}
    if portable and sys.platform == 'win32':
        for name in ('vcruntime140.dll', 'vcruntime140_1.dll', 'msvcp140.dll',
                     'vcomp140.dll', 'libiomp5md.dll', 'fbgemm.dll'):
            path = module_path(name)
            if not path or not path.is_relative_to(lab_env.ROOT):
                raise RuntimeError(f'Native dependency is not app-local: {name}: {path}')
            loaded[name] = str(path.relative_to(lab_env.ROOT))
        if module_path('libomp140.x86_64.dll'):
            raise RuntimeError('Old LLVM OpenMP dependency still loaded. Apply the runtime update.')
    x = torch.arange(16, dtype=torch.float32).reshape(4, 4)
    assert torch.isfinite(x @ x).all()
    if gpu:
        if not torch.cuda.is_available():
            raise RuntimeError('CUDA unavailable. Check the NVIDIA driver.')
        assert torch.isfinite(x.cuda() @ x.cuda()).all().item()
    return {'runtime_checks': 'passed', 'torch': torch.__version__,
            'torchaudio': torchaudio.__version__, 'torchvision': torchvision.__version__,
            'cuda_available': torch.cuda.is_available(), 'gpu_test': gpu,
            'native_modules': loaded, 'host_llvm_openmp_loaded': False}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--gpu', action='store_true')
    args = parser.parse_args()
    try:
        print(json.dumps(check(args.gpu), indent=2))
    except Exception as exc:
        print(f'Runtime check failed: {exc}\nApply the Windows runtime update from GitHub Releases. '
              'Do not download DLLs from unofficial sites.', file=sys.stderr)
        sys.exit(1)
