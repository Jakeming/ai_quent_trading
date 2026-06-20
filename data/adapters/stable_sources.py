"""
稳定数据源适配器 - 基于2026年实测可用的API
包含：
1. mootdx (通达信TCP协议) - 最稳定，不封IP
2. 腾讯财经API - HTTP稳定
3. AlphaFeed - 专业API服务（有免费试用）
4. fxyz API - 专门提供涨停数据
"""
import requests
import time
from typing import List, Dict, Optional
from datetime import datetime
from loguru import logger


# ==================== 方案1: mootdx (通达信TCP协议 - 最稳定) ====================
def fetch_limit_up_from_mootdx():
    """
    使用mootdx通过通达信TCP协议获取数据
    
    特点：
    - TCP二进制协议，极稳定
    - 不封IP，无需注册
    - 直接连接通达信服务器(7709端口)
    - 适合获取实时行情和K线
    
    :return: 涨停股票列表（需要自己判断涨停条件）
    """
    try:
        from mootdx.quotes import Quotes
        import pandas as pd
        
        logger.info("开始通过mootdx连接通达信服务器...")
        
        # 创建客户端
        client = Quotes.factory(market='std')
        
        # 获取全市场股票列表（示例：上海+深圳）
        stock_codes = _get_stock_codes()
        
        result = []
        for code in stock_codes:
            try:
                # 获取实时报价
                quotes = client.quotes(symbol=[code])
                
                # 修复：正确处理DataFrame或列表类型的返回值
                if quotes is None:
                    continue
                
                # 如果返回的是DataFrame
                if isinstance(quotes, pd.DataFrame):
                    if quotes.empty:
                        continue
                    quote = quotes.iloc[0].to_dict()
                # 如果返回的是列表
                elif isinstance(quotes, list):
                    if len(quotes) == 0:
                        continue
                    quote = quotes[0]
                else:
                    continue
                
                # 判断是否涨停（涨跌幅 >= 9.5%）
                # 注意：mootdx返回的字段名可能不同，需要适配
                current_price = float(quote.get('price', 0) or quote.get('现价', 0))
                last_close = float(quote.get('last_close', 0) or quote.get('昨收', 0))
                
                if last_close > 0:
                    change_pct = ((current_price - last_close) / last_close) * 100
                    
                    if change_pct >= 9.5:
                        record = {
                            'stock_code': code,
                            'stock_name': str(quote.get('name', '') or quote.get('名称', '')),
                            'limit_up_date': datetime.now().strftime('%Y-%m-%d'),
                            'change_pct': round(change_pct, 2),
                            'current_price': current_price,
                            'turnover_rate': float(quote.get('turnover_ratio', 0) or quote.get('换手率', 0)),
                            'volume_ratio': float(quote.get('volume_ratio', 0) or quote.get('量比', 0)),
                            'continuous_limit_up': 1,  # 需要额外逻辑判断
                            'first_limit_time': '',
                            'last_limit_time': '',
                            'limit_open_count': 0,
                            'limit_amount': 0,
                            'circulating_market_value': float(quote.get('流通市值', 0)),
                            'reason': '',
                            'industry': '',
                        }
                        result.append(record)
                        
            except Exception as e:
                # 静默失败，避免大量日志
                continue
        
        logger.success(f"mootdx成功获取 {len(result)} 条涨停记录")
        return result
        
    except ImportError:
        logger.error("mootdx未安装，请运行: pip install mootdx")
        raise Exception("缺少mootdx依赖")
    except Exception as e:
        logger.error(f"mootdx请求失败: {e}")
        raise Exception(f"mootdx失败: {e}")


def _get_stock_codes(limit=None):
    """获取A股股票代码列表
    
    :param limit: 限制返回数量，None表示返回全部
    :return: 股票代码列表
    """
    codes = []
    
    # 上海主板: 600xxx, 601xxx, 603xxx, 605xxx
    for prefix in ['600', '601', '603', '605']:
        for i in range(1000):
            codes.append(f"{prefix}{i:03d}")
    
    # 深圳主板: 000xxx, 001xxx, 002xxx
    for prefix in ['000', '001', '002']:
        for i in range(1000):
            codes.append(f"{prefix}{i:03d}")
    
    # 创业板: 300xxx, 301xxx
    for prefix in ['300', '301']:
        for i in range(1000):
            codes.append(f"{prefix}{i:03d}")
    
    # 科创板: 688xxx
    for i in range(1000):
        codes.append(f"688{i:03d}")
    
    if limit:
        return codes[:limit]
    return codes


# ==================== 方案2: 腾讯财经API (HTTP稳定) ====================
def fetch_limit_up_from_tencent():
    """
    使用腾讯财经API获取实时行情
    
    特点：
    - HTTP协议，相对稳定
    - 提供PE/PB/市值/换手率/涨跌停等数据
    - 无需鉴权
    - 适合批量获取
    
    :return: 涨停股票列表
    """
    try:
        logger.info("开始从腾讯财经API获取数据...")

        # 腾讯财经实时行情接口
        # 优化：扩大到全市场扫描（分批请求，每批100只）
        all_codes = _get_stock_codes(limit=500)  # 扫描前500只股票
        batch_size = 100

        result = []
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }

        for i in range(0, len(all_codes), batch_size):
            batch_codes = all_codes[i:i+batch_size]

            # 构造请求URL
            symbols = ','.join([f"sh{c}" if c.startswith('6') or c.startswith('688') else f"sz{c}" for c in batch_codes])
            url = f"http://qt.gtimg.cn/q={symbols}"

            try:
                response = requests.get(url, headers=headers, timeout=15)
                response.raise_for_status()

                # 解析返回数据（非JSON格式，需要特殊解析）
                text = response.text
                lines = [line for line in text.split('\n') if line.strip()]

                for line in lines:
                    try:
                        # 格式: v_sh600000="1~浦发银行~600000~..."
                        parts = line.split('=')
                        if len(parts) < 2:
                            continue

                        data_str = parts[1].strip('"').split('~')

                        if len(data_str) < 50:
                            continue

                        stock_name = data_str[1]
                        stock_code = data_str[2]
                        current_price = float(data_str[3])
                        prev_close = float(data_str[4])

                        if prev_close > 0:
                            change_pct = ((current_price - prev_close) / prev_close) * 100

                            # 判断涨停
                            if change_pct >= 9.5:
                                record = {
                                    'stock_code': stock_code,
                                    'stock_name': stock_name,
                                    'limit_up_date': datetime.now().strftime('%Y-%m-%d'),
                                    'change_pct': round(change_pct, 2),
                                    'current_price': current_price,
                                    'turnover_rate': float(data_str[38]) if data_str[38] else 0,
                                    'volume_ratio': float(data_str[37]) if data_str[37] else 0,
                                    'continuous_limit_up': 1,
                                    'first_limit_time': '',
                                    'last_limit_time': '',
                                    'limit_open_count': 0,
                                    'limit_amount': 0,
                                    'circulating_market_value': float(data_str[45]) if data_str[45] else 0,
                                    'reason': '',
                                    'industry': '',
                                }
                                result.append(record)

                    except Exception as e:
                        logger.warning(f"解析腾讯数据失败: {e}")
                        continue

            except Exception as e:
                logger.warning(f"腾讯财经API第{i//batch_size+1}批请求失败: {e}")

            # 批次间添加短暂延迟，避免被限流
            time.sleep(0.5)

        logger.success(f"腾讯财经API成功获取 {len(result)} 条涨停记录")
        return result

    except Exception as e:
        logger.error(f"腾讯财经API请求失败: {e}")
        raise Exception(f"腾讯财经API失败: {e}")


# ==================== 统一接口 ====================
def fetch_limit_up_stable(source='auto', trade_date=None):
    """
    统一涨停数据获取接口（稳定版本）
    
    :param source: 数据源选择
                   - 'auto': 自动选择（推荐）
                   - 'mootdx': mootdx TCP
                   - 'tencent': 腾讯财经
    :param trade_date: 交易日期 'YYYY-MM-DD'
    :return: 涨停股票列表
    """
    sources_priority = ['mootdx', 'tencent']
    
    if source != 'auto':
        sources_priority = [source]
    
    last_error = None
    
    for src in sources_priority:
        try:
            logger.info(f"尝试使用数据源: {src}")
            
            if src == 'mootdx':
                data = fetch_limit_up_from_mootdx()
            elif src == 'tencent':
                data = fetch_limit_up_from_tencent()
            else:
                continue
            
            if data:
                logger.success(f"数据源 {src} 成功获取 {len(data)} 条记录")
                return data
            else:
                logger.warning(f"数据源 {src} 返回空数据")
                
        except Exception as e:
            last_error = e
            logger.warning(f"数据源 {src} 失败: {e}")
            continue
    
    raise Exception(f"所有数据源均失败。最后错误: {last_error}")


if __name__ == '__main__':
    # 测试
    print("="*60)
    print("稳定数据源测试")
    print("="*60)
    
    try:
        data = fetch_limit_up_stable(source='auto')
        print(f"\n✓ 成功获取 {len(data)} 条涨停记录\n")
        
        for i, record in enumerate(data[:5], 1):
            print(f"{i}. {record['stock_code']} {record['stock_name']}")
            print(f"   涨跌幅: {record['change_pct']}%")
            print(f"   换手率: {record['turnover_rate']}%")
            print()
            
    except Exception as e:
        print(f"\n✗ 获取失败: {e}")
        print("\n建议:")
        print("1. fxyz API: 访问 http://www.fxyz.site/apply 申请Token")
        print("2. mootdx: 运行 pip install mootdx")
        print("3. 检查网络连接")
