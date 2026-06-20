"""
数据库迁移脚本：为stock_limit_up表添加新字段
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import create_engine, text
from loguru import logger


def migrate_database():
    """执行数据库迁移"""
    db_path = os.path.join(os.path.dirname(__file__), '..', 'data_storage', 'ai_quant_trading.db')
    db_url = f"sqlite:///{db_path}"
    
    logger.info(f"连接数据库: {db_url}")
    engine = create_engine(db_url, echo=False)
    
    try:
        with engine.connect() as conn:
            # 检查是否已经存在这些列
            result = conn.execute(text("PRAGMA table_info(stock_limit_up)"))
            columns = [row[1] for row in result.fetchall()]
            
            logger.info(f"当前表的列: {columns}")
            
            # 需要添加的新列
            new_columns = {
                'change_pct': 'DECIMAL(10,2)',
                'current_price': 'DECIMAL(10,3)',
                'circulating_market_value': 'DECIMAL(15,2)',
                'industry': 'VARCHAR(50)'
            }
            
            added_count = 0
            for col_name, col_type in new_columns.items():
                if col_name not in columns:
                    logger.info(f"添加列: {col_name} ({col_type})")
                    conn.execute(text(f"ALTER TABLE stock_limit_up ADD COLUMN {col_name} {col_type}"))
                    added_count += 1
                else:
                    logger.info(f"列已存在: {col_name}")
            
            conn.commit()
            
            if added_count > 0:
                logger.success(f"成功添加 {added_count} 个新列")
            else:
                logger.info("所有列已存在，无需迁移")
            
            # 验证迁移结果
            result = conn.execute(text("PRAGMA table_info(stock_limit_up)"))
            final_columns = [row[1] for row in result.fetchall()]
            logger.info(f"迁移后的列: {final_columns}")
            
    except Exception as e:
        logger.error(f"迁移失败: {e}")
        raise


if __name__ == '__main__':
    print("\n" + "="*80)
    print("数据库迁移: 为stock_limit_up表添加新字段")
    print("="*80)
    
    try:
        migrate_database()
        print("\n[SUCCESS] 迁移完成！")
        print("="*80)
    except Exception as e:
        print(f"\n[X] 迁移失败: {e}")
        import traceback
        traceback.print_exc()
