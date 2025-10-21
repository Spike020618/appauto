import pytest
import allure

import os
import yaml

from typing import Dict, List

from evalscope.run import run_task
from evalscope.config import TaskConfig

from appauto.operator.amaas_node import AMaaSNode
from appauto.manager.config_manager.config_logging import LoggingConfig
from testcases.amaas.gen_data import DefaultParams as DP

logger = LoggingConfig.get_logger("root")

amaas = AMaaSNode("192.168.110.21", ssh_user="qujing", ssh_passwd="MfbmFjoK6veIUGmftAGx", skip_api=True)


class TestAMaaSNodeCli:
    def test_nic_mac_addr():
        logger.info(amaas.cli.nic_mac_addr)
        assert amaas.cli.nic_mac_addr == "18:9B:A5:84:D4:80"

#from testcases.amaas.gen_data import amaas

@allure.epic("TestAMaaSEvalscope")
class TestAMaaSMoEModelConcurrencyAccessManagement:
    @pytest.mark.parametrize("model", DP.models)
    @pytest.mark.parametrize("tp", DP.tp)
    @pytest.makr.parametrize("mode", DP.test_modes)
    def test_ftransformsers(self, model, type, tp, test_mode):
        """
        evalscope: 拉取模型 -> 框架参数化运行模型测试
        """
        # start model
        params = amaas.cli.ftransformers.model_params(model, "llm", tp, test_mode)
        logger.info(params)
        rc, res, err = amaas.cli.ftransformers.start_model(model, "llm", tp, test_mode)
        if not rc:
            logger.info("rc is 0")

        params = get_test_param(model)
        for dataset, param in params:
            run_evaluation(datasets=dataset, params=param)
        #amaas.cli.ftransformers.start_model("GLM-4.5", "llm", "1", "performance")


def load_test_config(config_path: str = "./testcases/test_params/test_config.yaml") -> Dict:
    if not os.path.exists(config_path):
        raise FileNotFoundError(f"配置文件不存在: {config_path}")
    
    with open(config_path, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)
        return config
    
def get_test_param(model_name: str) -> List[Dict]:
    """获取模型的所有评测参数组合 - 每个数据集一个平的dict"""
    config = load_test_config()
    
    if model_name not in config.get('models', {}):
        raise ValueError(f"模型 '{model_name}' 的配置不存在")
    
    model_config = config['models'][model_name]
    common_config = config.get('common', {})
    
    param_list = []
    
    # 遍历所有数据集
    for dataset_name, dataset_config in model_config.get('datasets', {}).items():
        # 第一步：把common放进去
        eval_params = common_config.copy()
        
        # 第二步：把模型对应的除了datasets的字段放进去
        for key, value in model_config.items():
            if key != 'datasets':  # 排除datasets字段
                eval_params[key] = value
        
        # 第三步：把datasets展开，填入datasets和对应的datasets字段以及common字段的结合
        eval_params['datasets'] = dataset_name  # 设置当前数据集
        eval_params['model'] = model_name  # 设置模型名称
        
        # 添加数据集特定字段
        for key, value in dataset_config.items():
            eval_params[key] = value
        
        param_list.append(eval_params)
    
    return param_list

def run_evaluation(
    params: dict,
    ip: str = "192.168.110.21",
    port: int = 30000,
    model: str = "DeepSeek-R1",
    api_key: str = "AMES_ec2640eb92c6cbed_bea2b0c8abfb8885b870586a72761e61",
    datasets: str = "aime24",
    limit: int = None,
    disable_debug: bool = False,
    timeout: int = 6000,
    concurrency: int = 8,
    max_tokens: int = None,
    dataset_args: str = None,
):
    local_params = {
        'ip': ip,
        'port': port,
        'model': model,
        'api_key': api_key,
        'datasets': datasets,
        'limit': limit,
        'disable_debug': disable_debug,
        'timeout': timeout,
        'concurrency': concurrency,
        'max_tokens': max_tokens,
        'dataset_args': dataset_args
    }
    
    # 用params更新本地参数（params优先级更高）
    local_params.update(params)
    
    # 使用更新后的参数
    dataset_names = local_params['datasets'].strip().split()
    
    logger.info("Starting evaluation task...")

    task_cfg = TaskConfig(
        model=local_params['model'],
        datasets=dataset_names,
        debug=not local_params['disable_debug'],
        stream=True,
        timeout=int(local_params['timeout']),
        eval_batch_size=local_params['concurrency'],
        api_url=f"http://{local_params['ip']}:{local_params['port']}/v1/",
        api_key=local_params['api_key'],
        eval_type="openai_api",
        generation_config={
            "do_sample": True,
            "temperature": 0.6,
            "chat_template_kwargs": {"enable_thinking": False},
        },
    )

    if local_params['limit'] and isinstance(local_params['limit'], int):
        task_cfg.limit = local_params['limit']

    if local_params['dataset_args']:
        task_cfg.dataset_args = eval(local_params['dataset_args'])

    logger.info(task_cfg.generation_config)

    if local_params['max_tokens']:
        task_cfg.generation_config.max_tokens = int(local_params['max_tokens'])

    try:
        run_task(task_cfg=task_cfg)
        print("Evaluation task completed")
        return True
    except Exception as e:
        print(f"Task execution error: {str(e)}")
        return False