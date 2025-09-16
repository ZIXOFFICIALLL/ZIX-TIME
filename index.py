from flask import Flask, jsonify, request
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import secrets
import os

# إنشاء تطبيق Flask
app = Flask(__name__)

# إعداد قاعدة البيانات - Vercel يوفر DATABASE_URL تلقائياً
database_url = os.environ.get('DATABASE_URL')

# إذا كان الرابط يبدأ بـ postgres:// نغيره إلى postgresql://
if database_url and database_url.startswith('postgres://'):
    database_url = database_url.replace('postgres://', 'postgresql://', 1)

app.config['SQLALCHEMY_DATABASE_URI'] = database_url or 'sqlite:///codes.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# إنشاء كائن قاعدة البيانات
db = SQLAlchemy(app)

# 3. تعريف نموذج كود التفعيل
class ActivationCode(db.Model):
    __tablename__ = 'activation_codes'
    
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(50), unique=True, nullable=False)
    username = db.Column(db.String(100), nullable=False)
    password = db.Column(db.String(100), nullable=False)
    associated_name = db.Column(db.String(100), nullable=True)
    expiration_date = db.Column(db.DateTime, nullable=False)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'code': self.code,
            'username': self.username,
            'associated_name': self.associated_name,
            'expiration_date': self.expiration_date.isoformat(),
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat()
        }
    
    def is_expired(self):
        return datetime.utcnow() > self.expiration_date

# 4. إنشاء الجداول عند بدء التشغيل
@app.before_first_request
def create_tables():
    try:
        db.create_all()
        print("✅ تم إنشاء الجداول بنجاح")
    except Exception as e:
        print(f"❌ خطأ في إنشاء الجداول: {e}")

# 5. الصفحة الرئيسية
@app.route('/')
def home():
    return jsonify({
        "message": "مرحباً بك في نظام أكواد التفعيل!",
        "version": "1.0.0",
        "endpoints": {
            "GET /codes": "جلب جميع الأكواد",
            "GET /codes/<id>": "جلب كود محدد",
            "POST /create": "إنشاء كود جديد",
            "PUT /update/<id>": "تحديث كود",
            "GET /validate": "التحقق من صحة كود"
        }
    })

# 6. جلب جميع الأكواد
@app.route('/codes', methods=['GET'])
def get_all_codes():
    try:
        codes = ActivationCode.query.order_by(ActivationCode.created_at.desc()).all()
        
        return jsonify({
            "success": True,
            "count": len(codes),
            "codes": [code.to_dict() for code in codes]
        })
        
    except Exception as e:
        return jsonify({
            "success": False,
            "error": f"حدث خطأ: {str(e)}"
        }), 500

# 7. جلب كود محدد
@app.route('/codes/<int:code_id>', methods=['GET'])
def get_single_code(code_id):
    try:
        code = ActivationCode.query.get(code_id)
        
        if not code:
            return jsonify({
                "success": False,
                "error": "الكود غير موجود"
            }), 404
            
        return jsonify({
            "success": True,
            "code": code.to_dict()
        })
        
    except Exception as e:
        return jsonify({
            "success": False,
            "error": f"حدث خطأ: {str(e)}"
        }), 500

# 8. إنشاء كود جديد
@app.route('/create', methods=['POST'])
def create_new_code():
    try:
        # جلب البيانات من الطلب
        data = request.get_json()
        
        if not data:
            return jsonify({
                "success": False,
                "error": "لم يتم تقديم أي بيانات"
            }), 400
        
        # التحقق من البيانات المطلوبة
        if not data.get('username') or not data.get('password'):
            return jsonify({
                "success": False,
                "error": "يجب تقديم اسم المستخدم وكلمة المرور"
            }), 400
        
        # معالجة تاريخ الانتهاء
        expiration_date_str = data.get('expiration_date', '2024-12-31T23:59:59')
        try:
            expiration_date = datetime.fromisoformat(expiration_date_str.replace('Z', '+00:00'))
        except ValueError:
            return jsonify({
                "success": False,
                "error": "صيغة التاريخ غير صحيحة. استخدم YYYY-MM-DDTHH:MM:SS"
            }), 400
        
        # إنشاء كود عشوائي
        new_code = secrets.token_hex(8).upper()
        
        # إنشاء كود التفعيل في قاعدة البيانات
        activation_code = ActivationCode(
            code=new_code,
            username=data['username'],
            password=data['password'],
            associated_name=data.get('associated_name', ''),
            expiration_date=expiration_date
        )
        
        db.session.add(activation_code)
        db.session.commit()
        
        return jsonify({
            "success": True,
            "message": "تم إنشاء الكود بنجاح",
            "code": activation_code.to_dict()
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            "success": False,
            "error": f"حدث خطأ: {str(e)}"
        }), 500

# 9. تحديث كود موجود
@app.route('/update/<int:code_id>', methods=['PUT'])
def update_existing_code(code_id):
    try:
        code = ActivationCode.query.get(code_id)
        
        if not code:
            return jsonify({
                "success": False,
                "error": "الكود غير موجود"
            }), 404
        
        data = request.get_json()
        if not data:
            return jsonify({
                "success": False,
                "error": "لم يتم تقديم أي بيانات"
            }), 400
        
        # تحديث الاسم المرتبط إذا تم تقديمه
        if 'associated_name' in data:
            code.associated_name = data['associated_name']
        
        # تحديث تاريخ الانتهاء إذا تم تقديمه
        if 'expiration_date' in data:
            try:
                code.expiration_date = datetime.fromisoformat(
                    data['expiration_date'].replace('Z', '+00:00')
                )
            except ValueError:
                return jsonify({
                    "success": False,
                    "error": "صيغة التاريخ غير صحيحة"
                }), 400
        
        # تحديث حالة التنشيط إذا تم تقديمه
        if 'is_active' in data:
            code.is_active = bool(data['is_active'])
        
        db.session.commit()
        
        return jsonify({
            "success": True,
            "message": "تم تحديث الكود بنجاح",
            "code": code.to_dict()
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            "success": False,
            "error": f"حدث خطأ: {str(e)}"
        }), 500

# 10. التحقق من صحة كود
@app.route('/validate', methods=['GET'])
def validate_code():
    try:
        # جلب البيانات من query parameters
        code = request.args.get('code')
        username = request.args.get('username')
        password = request.args.get('password')
        
        if not code or not username or not password:
            return jsonify({
                "success": False,
                "error": "يجب تقديم الكود واسم المستخدم وكلمة المرور"
            }), 400
        
        # البحث عن الكود في قاعدة البيانات
        activation_code = ActivationCode.query.filter_by(
            code=code, 
            username=username
        ).first()
        
        if not activation_code:
            return jsonify({
                "success": False,
                "error": "الكود غير صحيح"
            }), 404
        
        if activation_code.password != password:
            return jsonify({
                "success": False,
                "error": "كلمة المرور غير صحيحة"
            }), 401
        
        if not activation_code.is_active:
            return jsonify({
                "success": False,
                "error": "الكود غير مفعل"
            }), 403
        
        if activation_code.is_expired():
            return jsonify({
                "success": False,
                "error": "الكود منتهي الصلاحية"
            }), 403
        
        return jsonify({
            "success": True,
            "message": "الكود صالح للاستخدام",
            "code": activation_code.to_dict()
        })
        
    except Exception as e:
        return jsonify({
            "success": False,
            "error": f"حدث خطأ: {str(e)}"
        }), 500

# 11. معالج الأخطاء
@app.errorhandler(404)
def not_found(error):
    return jsonify({
        "success": False,
        "error": "الصفحة غير موجودة"
    }), 404

@app.errorhandler(500)
def internal_error(error):
    return jsonify({
        "success": False,
        "error": "خطأ داخلي في الخادم"
    }), 500

# 12. تشغيل التطبيق
if __name__ == '__main__':
    app.run(debug=True)