# snowflake.py
# -*- coding: utf-8 -*-
import time
import logging


class SnowflakeGenerator:
    """
    简易雪花 ID 生成器，生成 64 位整数 ID。
    结构：41 位时间戳 + 10 位 worker_id + 12 位序列号
    """
    def __init__(self, worker_id: int = 1):
        self.worker_id = worker_id & 0x3FF  # 10 bits
        self.sequence = 0
        self.last_timestamp = -1
        self.epoch = 1700000000000  # 自定义起始时间（ms）

    def _timestamp(self) -> int:
        return int(time.time() * 1000) - self.epoch

    def generate(self) -> int:
        ts = self._timestamp()
        if ts == self.last_timestamp:
            self.sequence = (self.sequence + 1) & 0xFFF  # 12 bits
        else:
            self.sequence = 0
            self.last_timestamp = ts
        return (ts << 22) | (self.worker_id << 12) | self.sequence


# 进程级单例，全局共享同一个生成器实例
snowflake = SnowflakeGenerator()
