"""首听 · 付费播客试听纠偏。按命令和资源名称注册业务入口。"""
from domain import clip_handler
from domain import calibrate_handler
from domain import expose_handler
from domain import listen_handler
from domain import recommend_handler

ACTIONS = {
    'clip': clip_handler,
    'calibrate': calibrate_handler,
    'expose': expose_handler,
    'listen': listen_handler,
    'recommend': recommend_handler,
}
TABLES = {module.TABLE: module.Model for module in ACTIONS.values()}
NAME = '首听 · 付费播客试听纠偏'
