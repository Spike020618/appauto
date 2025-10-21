import yaml, os
from typing import Literal, Optional, Dict, List
from appauto.manager.client_manager import BaseLinux
from appauto.manager.utils_manager.format_output import remove_line_break
from appauto.manager.config_manager.config_logging import LoggingConfig
from appauto.operator.amaas_node.cli.amaas_node_cli import AMaaSDocker

from appauto.manager.file_manager.handle_yml import YMLHandler

logger = LoggingConfig.get_logger()

class BaseGenerator():
    def __init__(self, docker: AMaaSDocker):
        self.docker = docker
        self.path = "./src/appauto/params_specs"
    
    def model_params(
        self,
        model_name: str,
        type: Literal["llm", "vlm", "embedding", "rerank", "parser", "audio"],
        tp: Literal[1, 2, 4, 8],
        mode: Literal["default", "performance", "correctness"]
    ) -> Dict:
        file_path = self._build_file_path(type, model_name)
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"param not exist: {file_path}")        
        config = self._load_yaml_config(file_path)

        params = {}
        if 'common' in config:
            params.update(config['common'])
        if mode in config and str(tp) in config[mode]:
            params.update(config[mode][str(tp)])
        else:
            raise ValueError(f"{tp} in '{mode}' not exist")
        
        return params
    
    def _build_file_path(self, type: str, model_name: str) -> str:
        filename = model_name.replace("/", "_").replace(":", "_").replace(" ", "_").replace(".", "_")
        file_path = os.path.join(self.path, type, f"{filename}.yaml")
        return file_path
    
    def _load_yaml_config(self, file_path: str) -> Dict:
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
            return config
        except yaml.YAMLError as e:
            raise ValueError(f"parse {file_path} failed, error: {e}")
        except Exception as e:
            raise ValueError(f"load {file_path} failed, error: {e}")
    
    def list_available_models(self, type: str) -> list:
        type_path = os.path.join(self.path, type)
        
        if not os.path.exists(type_path):
            return []
        
        models = []
        for filename in os.listdir(type_path):
            if filename.endswith('.yaml') or filename.endswith('.yml'):
                model_name = filename.rsplit('.', 1)[0]
                models.append(model_name)
        
        return models
    
    def _model_start_cmd(
        self,
        model_name: str,
        type: Literal["llm", "vlm", "embedding", "rerank", "parser", "audio"],
        tp: Literal[1, 2, 4, 8],
        mode: Literal["default", "performance", "correctness"]
    ):
        cmd_parts = [
            "nohup env PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True",
            "python -m ftransformers.launch_server"
        ]

        params = self.model_params(model_name, type, tp, mode)
        for key, value in params.items():            
            if isinstance(value, bool):
                if value:
                    cmd_parts.append(f"--{key}")
            elif isinstance(value, (int, float)):
                cmd_parts.append(f"--{key} {value}")
            else:
                cmd_parts.append(f"--{key} {value}")
        
        # 构建完整命令
        base_cmd = " ".join(cmd_parts)
        log_file = f"{type}_{model_name}_{mode}_{tp}.log"
        full_cmd = f"{base_cmd} > {log_file} 2>&1 &"
        
        return full_cmd
        ...
    
    def _model_stop_cmd(self, model_name: str):
        ...

class AMaaSFtransformers(BaseGenerator):
    def __init__(self, docker: AMaaSDocker):
        self.docker = docker
        self.ctn_name = "zhiwen-ft"
    
    def run_cmd(self, cmd: str):
        return self.docker.run_cnt_cmd(self.ctn_name, cmd)
    
    def prepare_env(self, packages: List[str] = None, env_name: str = "evalscope"):
        ...
    
    def _conda_cmd(self, env_name: str = "ftransformers") -> str:
        cmd = f"conda activate {env_name}"
        return self.docker.run_cnt_cmd(self.ctn_name, cmd)

    def start_model(self, model_name: str, type: str, tp: int, mode: str):
        cmd = self._model_start_cmd(model_name, type, tp, mode)
        cmd = self._conda_cmd("ftransformers") + " && " + cmd
        return self.docker.run_cnt_cmd(self.ctn_name, cmd)

    def stop_model(self, model_name: str):
        cmd = self._model_stop_cmd(model_name)
        return self.docker.run_cnt_cmd(self.ctn_name, cmd)
        ...
    
    def run_test(self, test_cmd: str):
        cmd = f"{self._conda_cmd("evalscope")} && {test_cmd}"
        return self.docker.run_cnt_cmd(self.ctn_name, cmd)


class AMaaSSglang(BaseGenerator):
    def __init__(self, docker: AMaaSDocker):
        self.docker = docker
        #self.ctn_name = "zhiwen-ft"
    
    def run_cmd(self, cmd: str):
        return self.docker.run_cnt_cmd(self.ctn_name, cmd)
    
    def prepare_env(self, packages: List[str] = None, env_name: str = "evalscope"):
        ...
    
    def _conda_cmd(self, env_name: str = "sglang") -> str:
        cmd = f"conda activate {env_name}"
        return cmd

    def start_model(self, model_name: str, type: str, tp: int, mode: str):
        cmd = self._model_start_cmd(model_name, type, tp, mode)
        cmd = self._conda_cmd("sglang") + " && " + cmd
        return self.run_cmd(cmd)

    def stop_model(self, model_name: str):
        cmd = self._model_stop_cmd(model_name)
        return self.run_cmd(cmd)
        ...
    
    def run_test(self, test_cmd: str):
        cmd = f"{self._run_conda_cmd("evalscope")} && {test_cmd}"
        return self.run_cmd(cmd)