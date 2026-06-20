-- ============================================
-- AI量化交易系统 数据库初始化脚本 (MySQL)
-- 执行方式：mysql -u root -p < init_db.sql
-- ============================================

-- 创建数据库（如尚未创建）
CREATE DATABASE IF NOT EXISTS ai_quant_trading
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE ai_quant_trading;

-- ============================================
-- 1. 涨停股票基础数据表
-- ============================================
CREATE TABLE IF NOT EXISTS stock_limit_up (
    id              INT AUTO_INCREMENT PRIMARY KEY COMMENT '主键ID',
    stock_code      VARCHAR(10)     NOT NULL COMMENT '股票代码',
    stock_name      VARCHAR(50)     NOT NULL COMMENT '股票名称',
    limit_up_date   DATE            NOT NULL COMMENT '涨停日期',
    continuous_limit_up INT         DEFAULT 0 COMMENT '连续涨停次数',
    first_limit_up_time TIME        DEFAULT NULL COMMENT '首次封板时间',
    last_limit_up_time  TIME        DEFAULT NULL COMMENT '最后封板时间',
    limit_up_open_times INT        DEFAULT 0 COMMENT '开板次数',
    turnover_rate   DECIMAL(10,2)   DEFAULT 0.00 COMMENT '换手率(%)',
    volume_ratio    DECIMAL(10,2)   DEFAULT 0.00 COMMENT '量比',
    market_cap      DECIMAL(15,2)   DEFAULT 0.00 COMMENT '流通市值(亿元)',
    reason          TEXT            DEFAULT NULL COMMENT '涨停原因',
    is_st           TINYINT(1)      DEFAULT 0 COMMENT '是否ST(0=否,1=是)',
    created_at      DATETIME        DEFAULT CURRENT_TIMESTAMP COMMENT '数据采集时间',
    INDEX idx_date (limit_up_date),
    INDEX idx_code (stock_code),
    INDEX idx_continuous (continuous_limit_up)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='涨停股票基础数据';

-- ============================================
-- 2. AI分析结果表
-- ============================================
CREATE TABLE IF NOT EXISTS ai_analysis_result (
    id                  INT AUTO_INCREMENT PRIMARY KEY COMMENT '主键ID',
    stock_code          VARCHAR(10)     NOT NULL COMMENT '股票代码',
    analysis_date       DATE            NOT NULL COMMENT '分析日期',
    fundamental_summary TEXT            DEFAULT NULL COMMENT '基本面快评(LLM生成)',
    technical_score     INT             DEFAULT 0 COMMENT '技术面综合评分(1-100)',
    sentiment_score     INT             DEFAULT 0 COMMENT '市场情绪评分(1-100)',
    final_decision      VARCHAR(20)     DEFAULT NULL COMMENT '最终决策(BUY/HOLD/SELL/T_FOR_TRADE)',
    decision_reason     TEXT            DEFAULT NULL COMMENT '决策理由',
    risk_level          VARCHAR(10)     DEFAULT NULL COMMENT '风险评估(LOW/MEDIUM/HIGH)',
    prompt_used         TEXT            DEFAULT NULL COMMENT '使用的完整Prompt',
    llm_response_raw    TEXT            DEFAULT NULL COMMENT 'LLM原始返回(JSON)',
    created_at          DATETIME        DEFAULT CURRENT_TIMESTAMP COMMENT '记录创建时间',
    INDEX idx_code_date (stock_code, analysis_date),
    INDEX idx_decision (final_decision)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='AI分析结果';

-- ============================================
-- 3. 交易记录表
-- ============================================
CREATE TABLE IF NOT EXISTS trade_record (
    id              INT AUTO_INCREMENT PRIMARY KEY COMMENT '主键ID',
    trade_id        VARCHAR(64)     NOT NULL COMMENT '交易唯一标识',
    stock_code      VARCHAR(10)     NOT NULL COMMENT '股票代码',
    trade_type      VARCHAR(10)     NOT NULL COMMENT '交易类型(BUY/SELL)',
    trade_price     DECIMAL(10,3)   NOT NULL COMMENT '成交价格',
    trade_volume    INT             NOT NULL COMMENT '成交数量(股)',
    trade_amount    DECIMAL(15,2)   NOT NULL COMMENT '成交金额',
    commission_fee  DECIMAL(10,2)   DEFAULT 0.00 COMMENT '佣金',
    stamp_tax       DECIMAL(10,2)   DEFAULT 0.00 COMMENT '印花税',
    transfer_fee    DECIMAL(10,2)   DEFAULT 0.00 COMMENT '过户费',
    slippage        DECIMAL(10,3)   DEFAULT 0.000 COMMENT '滑点(实际-预期)',
    trade_time      DATETIME        NOT NULL COMMENT '成交时间',
    strategy_name   VARCHAR(50)     DEFAULT NULL COMMENT '执行策略名称',
    order_status    VARCHAR(20)     DEFAULT 'PENDING' COMMENT '订单状态(PENDING/PARTIAL/FILLED/CANCELLED/FAILED)',
    created_at      DATETIME        DEFAULT CURRENT_TIMESTAMP COMMENT '记录创建时间',
    UNIQUE KEY uk_trade_id (trade_id),
    INDEX idx_code (stock_code),
    INDEX idx_time (trade_time),
    INDEX idx_status (order_status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='交易记录';

-- ============================================
-- 4. 风控事件日志表
-- ============================================
CREATE TABLE IF NOT EXISTS risk_event_log (
    id              INT AUTO_INCREMENT PRIMARY KEY COMMENT '主键ID',
    event_id        VARCHAR(64)     NOT NULL COMMENT '事件唯一标识',
    event_type      VARCHAR(50)     NOT NULL COMMENT '事件类型(STOP_LOSS/DAILY_LIMIT/POSITION_LIMIT/CIRCUIT_BREAKER)',
    trigger_value   DECIMAL(15,4)   NOT NULL COMMENT '触发时的具体数值',
    threshold       DECIMAL(15,4)   NOT NULL COMMENT '阈值',
    event_time      DATETIME        NOT NULL COMMENT '触发时间',
    action_taken    VARCHAR(100)    DEFAULT NULL COMMENT '系统采取的动作',
    alert_sent      TINYINT(1)      DEFAULT 0 COMMENT '是否已告警(0=否,1=是)',
    created_at      DATETIME        DEFAULT CURRENT_TIMESTAMP COMMENT '记录创建时间',
    UNIQUE KEY uk_event_id (event_id),
    INDEX idx_type (event_type),
    INDEX idx_time (event_time)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='风控事件日志';

-- ============================================
-- 5. 回测绩效表
-- ============================================
CREATE TABLE IF NOT EXISTS backtest_performance (
    id                INT AUTO_INCREMENT PRIMARY KEY COMMENT '主键ID',
    test_id           VARCHAR(64)     NOT NULL COMMENT '回测任务ID',
    start_date        DATE            NOT NULL COMMENT '回测起始日期',
    end_date          DATE            NOT NULL COMMENT '回测结束日期',
    initial_capital   DECIMAL(15,2)   NOT NULL COMMENT '初始资金',
    final_capital     DECIMAL(15,2)   NOT NULL COMMENT '最终资金',
    total_return      DECIMAL(10,4)   DEFAULT 0.0000 COMMENT '总收益率(%)',
    annual_return     DECIMAL(10,4)   DEFAULT 0.0000 COMMENT '年化收益率(%)',
    max_drawdown      DECIMAL(10,4)   DEFAULT 0.0000 COMMENT '最大回撤率(%)',
    sharpe_ratio      DECIMAL(10,4)   DEFAULT 0.0000 COMMENT '夏普比率',
    win_rate          DECIMAL(10,4)   DEFAULT 0.0000 COMMENT '胜率(%)',
    profit_loss_ratio DECIMAL(10,4)   DEFAULT 0.0000 COMMENT '盈亏比',
    total_trades      INT             DEFAULT 0 COMMENT '总交易次数',
    strategy_name     VARCHAR(50)     DEFAULT NULL COMMENT '策略名称',
    created_at        DATETIME        DEFAULT CURRENT_TIMESTAMP COMMENT '记录创建时间',
    UNIQUE KEY uk_test_id (test_id),
    INDEX idx_date_range (start_date, end_date),
    INDEX idx_strategy (strategy_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='回测绩效数据';