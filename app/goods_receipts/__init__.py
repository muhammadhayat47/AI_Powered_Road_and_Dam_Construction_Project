from flask import Blueprint

bp = Blueprint('goods_receipts', __name__, url_prefix='/goods-receipts')

from app.goods_receipts import routes
