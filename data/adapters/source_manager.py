"""
数据源管理器
统一管理多个数据源，实现故障转移和负载均衡
"""
from enum import Enum
from typing import List, Dict, Optional
from dataclasses import dataclass
from loguru import logger
import time
import random


class DataSourceType(Enum):
    """数据源类型"""
    EASTMONEY = "eastmoney"  # 东方财富
    TONGHUASHUN = "tonghuashun"  # 同花顺
    SINA = "sina"  # 新浪财经
    TENCENT = "tencent"  # 腾讯财经


class DataSourceStatus(Enum):
    """数据源状态"""
    AVAILABLE = "available"  # 可用
    RATE_LIMITED = "rate_limited"  # 被限流
    UNAVAILABLE = "unavailable"  # 不可用
    COOLDOWN = "cooldown"  # 冷却中


@dataclass
class DataSourceConfig:
    """数据源配置"""
    name: str
    source_type: DataSourceType
    priority: int  # 优先级（数字越小优先级越高）
    max_requests_per_minute: int  # 每分钟最大请求数
    cooldown_seconds: int  # 失败后冷却时间（秒）
    requires_human_like: bool = False  # 是否需要模拟人类行为
    
    def __post_init__(self):
        self.status = DataSourceStatus.AVAILABLE
        self.last_request_time = 0
        self.consecutive_failures = 0
        self.total_requests = 0
        self.successful_requests = 0


class RateLimiter:
    """速率限制器"""
    
    def __init__(self, max_requests: int, time_window: int = 60):
        """
        :param max_requests: 时间窗口内最大请求数
        :param time_window: 时间窗口（秒）
        """
        self.max_requests = max_requests
        self.time_window = time_window
        self.request_times: List[float] = []
    
    def acquire(self):
        """获取请求许可，如果超限则等待"""
        now = time.time()
        
        # 清理过期的请求记录
        self.request_times = [
            t for t in self.request_times 
            if now - t < self.time_window
        ]
        
        if len(self.request_times) >= self.max_requests:
            # 计算需要等待的时间
            oldest_request = min(self.request_times)
            wait_time = self.time_window - (now - oldest_request) + random.uniform(0.5, 1.5)
            
            if wait_time > 0:
                logger.warning(f"触发速率限制，等待 {wait_time:.2f} 秒...")
                time.sleep(wait_time)
                
                # 重新清理
                now = time.time()
                self.request_times = [
                    t for t in self.request_times 
                    if now - t < self.time_window
                ]
        
        self.request_times.append(time.time())


class HumanLikeBehavior:
    """模拟人类行为"""
    
    @staticmethod
    def random_delay(min_seconds: float = 1.0, max_seconds: float = 3.0):
        """随机延迟"""
        delay = random.uniform(min_seconds, max_seconds)
        logger.debug(f"模拟人类行为，延迟 {delay:.2f} 秒")
        time.sleep(delay)
    
    @staticmethod
    def jitter(base_delay: float, jitter_range: float = 0.5):
        """添加抖动"""
        jitter_amount = random.uniform(-jitter_range, jitter_range)
        return max(0.1, base_delay + jitter_amount)
    
    @staticmethod
    def simulate_browsing():
        """模拟浏览行为（短暂停顿）"""
        pause = random.uniform(0.3, 1.0)
        time.sleep(pause)


class DataSourceManager:
    """数据源管理器"""
    
    def __init__(self):
        self.sources: Dict[DataSourceType, DataSourceConfig] = {}
        self.rate_limiters: Dict[DataSourceType, RateLimiter] = {}
        self.human_behavior = HumanLikeBehavior()
        
        # 注册默认数据源
        self._register_default_sources()
    
    def _register_default_sources(self):
        """注册默认数据源"""
        
        # 东方财富 - 需要模拟人类行为，严格限流
        eastmoney_config = DataSourceConfig(
            name="东方财富",
            source_type=DataSourceType.EASTMONEY,
            priority=1,
            max_requests_per_minute=10,  # 每分钟最多10次
            cooldown_seconds=300,  # 失败后冷却5分钟
            requires_human_like=True
        )
        self.sources[DataSourceType.EASTMONEY] = eastmoney_config
        self.rate_limiters[DataSourceType.EASTMONEY] = RateLimiter(10, 60)
        
        # 同花顺 - 相对宽松
        ths_config = DataSourceConfig(
            name="同花顺",
            source_type=DataSourceType.TONGHUASHUN,
            priority=2,
            max_requests_per_minute=20,
            cooldown_seconds=120,
            requires_human_like=False
        )
        self.sources[DataSourceType.TONGHUASHUN] = ths_config
        self.rate_limiters[DataSourceType.TONGHUASHUN] = RateLimiter(20, 60)
        
        # 新浪财经 - 较宽松
        sina_config = DataSourceConfig(
            name="新浪财经",
            source_type=DataSourceType.SINA,
            priority=3,
            max_requests_per_minute=30,
            cooldown_seconds=60,
            requires_human_like=False
        )
        self.sources[DataSourceType.SINA] = sina_config
        self.rate_limiters[DataSourceType.SINA] = RateLimiter(30, 60)
        
        logger.info(f"已注册 {len(self.sources)} 个数据源")
    
    def get_available_sources(self) -> List[DataSourceConfig]:
        """获取可用的数据源（按优先级排序）"""
        available = []
        
        for source in self.sources.values():
            if self._is_source_available(source):
                available.append(source)
        
        # 按优先级排序
        available.sort(key=lambda x: x.priority)
        return available
    
    def _is_source_available(self, source: DataSourceConfig) -> bool:
        """检查数据源是否可用"""
        now = time.time()
        
        # 检查冷却时间
        if source.status == DataSourceStatus.COOLDOWN:
            last_failure_time = getattr(source, 'last_failure_time', 0)
            if now - last_failure_time < source.cooldown_seconds:
                logger.debug(f"数据源 {source.name} 处于冷却期")
                return False
            else:
                # 冷却期结束，恢复为可用
                source.status = DataSourceStatus.AVAILABLE
                logger.info(f"数据源 {source.name} 冷却期结束")
        
        # 检查是否被限流
        if source.status == DataSourceStatus.RATE_LIMITED:
            logger.warning(f"数据源 {source.name} 被限流")
            return False
        
        # 检查是否不可用
        if source.status == DataSourceStatus.UNAVAILABLE:
            logger.warning(f"数据源 {source.name} 不可用")
            return False
        
        return True
    
    def before_request(self, source_type: DataSourceType):
        """请求前的处理（限流、模拟人类行为等）"""
        source = self.sources[source_type]
        
        # 更新统计
        source.total_requests += 1
        
        # 速率限制
        if source_type in self.rate_limiters:
            self.rate_limiters[source_type].acquire()
        
        # 模拟人类行为
        if source.requires_human_like:
            # 随机延迟
            self.human_behavior.random_delay(1.0, 2.5)
            
            # 偶尔模拟浏览停顿
            if random.random() < 0.3:
                self.human_behavior.simulate_browsing()
        
        # 记录请求时间
        source.last_request_time = time.time()
    
    def on_success(self, source_type: DataSourceType):
        """请求成功后的处理"""
        source = self.sources[source_type]
        source.successful_requests += 1
        source.consecutive_failures = 0
        source.status = DataSourceStatus.AVAILABLE
        
        logger.debug(f"数据源 {source.name} 请求成功")
    
    def on_failure(self, source_type: DataSourceType, error: Exception):
        """请求失败后的处理"""
        source = self.sources[source_type]
        source.consecutive_failures += 1
        
        logger.warning(
            f"数据源 {source.name} 请求失败 "
            f"(连续失败次数: {source.consecutive_failures}): {error}"
        )
        
        # 连续失败多次，进入冷却期
        if source.consecutive_failures >= 3:
            source.status = DataSourceStatus.COOLDOWN
            source.last_failure_time = time.time()
            logger.error(
                f"数据源 {source.name} 连续失败{source.consecutive_failures}次，"
                f"进入冷却期 {source.cooldown_seconds} 秒"
            )
        
        # 检查是否是限流错误
        error_msg = str(error).lower()
        if any(keyword in error_msg for keyword in ['rate limit', 'too many', '429']):
            source.status = DataSourceStatus.RATE_LIMITED
            logger.warning(f"数据源 {source.name} 被限流")
    
    def get_source_stats(self) -> Dict[str, Dict]:
        """获取所有数据源的统计信息"""
        stats = {}
        
        for source_type, source in self.sources.items():
            success_rate = (
                (source.successful_requests / source.total_requests * 100)
                if source.total_requests > 0 else 0
            )
            
            stats[source.name] = {
                "type": source_type.value,
                "priority": source.priority,
                "status": source.status.value,
                "total_requests": source.total_requests,
                "successful_requests": source.successful_requests,
                "success_rate": f"{success_rate:.2f}%",
                "consecutive_failures": source.consecutive_failures,
                "last_request": time.strftime(
                    '%Y-%m-%d %H:%M:%S',
                    time.localtime(source.last_request_time)
                ) if source.last_request_time > 0 else "Never"
            }
        
        return stats
    
    def reset_source(self, source_type: DataSourceType):
        """重置数据源状态"""
        if source_type in self.sources:
            source = self.sources[source_type]
            source.status = DataSourceStatus.AVAILABLE
            source.consecutive_failures = 0
            logger.info(f"数据源 {source.name} 状态已重置")


# 全局单例
data_source_manager = DataSourceManager()
