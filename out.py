from ar_lang.runtime import *  # noqa: F401,F403
اطبع("enter a first num:")
س=تحويل_إلي_عدد(مدخل())
اطبع(":enter a obration")
ص=مدخل()
اطبع("enter a sec num:")
ع=تحويل_إلي_عدد(مدخل())
if(ص=="+"):
    اطبع(س+ع)
if(ص=="-"):
    اطبع(س-ع)
if(ص=="*"):
    اطبع(س*ع)
if(ص=="/"):
    اطبع(س/ع)    