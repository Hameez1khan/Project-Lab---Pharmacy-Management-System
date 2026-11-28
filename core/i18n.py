CATALOG = {
    "login": ("Log in", "Bejelentkezés", "تسجيل الدخول"),
    "username": ("Username", "Felhasználónév", "اسم المستخدم"),
    "password": ("Password", "Jelszó", "كلمة المرور"),
    "proceed": ("Sign in", "Belépés", "دخول"),
    "workspace": ("Workspace", "Munkaterület", "مساحة العمل"),
    "welcome": ("Welcome back", "Üdvözöljük", "مرحباً بعودتك"),
    "settings": ("Settings", "Beállítások", "الإعدادات"),
    "users": ("Team members", "Munkatársak", "فريق العمل"),
    "logout": ("Log out", "Kijelentkezés", "تسجيل الخروج"),
    "language": ("Language", "Nyelv", "اللغة"),
    "admin": ("Administrator", "Rendszergazda", "مسؤول النظام"),
    "pharmacist": ("Pharmacist", "Gyógyszerész", "صيدلي"),
    "role": ("Role", "Szerepkör", "الدور"),
    "active": ("Active", "Aktív", "نشط"),
    "inactive": ("Inactive", "Inaktív", "غير نشط"),
    "save": ("Save", "Mentés", "حفظ"),
    "create_user": ("Add team member", "Munkatárs hozzáadása", "إضافة عضو"),
    "change_password": ("Change password", "Jelszó módosítása", "تغيير كلمة المرور"),
    "current_password": ("Current password", "Jelenlegi jelszó", "كلمة المرور الحالية"),
    "new_password": ("New password", "Új jelszó", "كلمة المرور الجديدة"),
    "confirm_password": ("Confirm password", "Jelszó megerősítése", "تأكيد كلمة المرور"),
    "invalid_login": ("Incorrect username or password.", "Hibás felhasználónév vagy jelszó.", "اسم المستخدم أو كلمة المرور غير صحيحة."),
    "throttled": ("Too many attempts. Try again in 15 minutes.", "Túl sok próbálkozás. Próbálja újra 15 perc múlva.", "محاولات كثيرة. حاول بعد 15 دقيقة."),
    "forbidden": ("Administrator access required.", "Rendszergazdai jogosultság szükséges.", "يلزم وصول المسؤول."),
    "csrf": ("Your session could not be verified. Reload and try again.", "A munkamenet nem ellenőrizhető. Frissítse az oldalt.", "تعذر التحقق من الجلسة. أعد تحميل الصفحة."),
    "saved": ("Changes saved.", "Módosítások mentve.", "تم حفظ التغييرات."),
    "invalid_form": ("Check the fields and try again.", "Ellenőrizze a mezőket és próbálja újra.", "راجع الحقول وحاول مجدداً."),
    "password_rules": ("Use at least 10 characters, not a common or entirely numeric password.", "Legalább 10 karakter; ne legyen gyakori vagy csak számokból álló jelszó.", "استخدم 10 أحرف على الأقل، وليست كلمة شائعة أو أرقاماً فقط."),
    "account": ("Your account", "Az Ön fiókja", "حسابك"),
    "status": ("Status", "Állapot", "الحالة"),
}

def tr(key, language="en"):
    return CATALOG[key][{"en": 0, "hu": 1, "ar": 2}.get(language, 0)]

def context(request):
    return {"language": request.language, "direction": "rtl" if request.language == "ar" else "ltr"}
