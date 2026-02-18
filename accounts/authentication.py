# accounts/authentication.py
from django.contrib.auth.models import User
from django.conf import settings
from ldap3 import Server, Connection, ALL, SUBTREE
from ldap3.core.exceptions import LDAPBindError, LDAPSocketOpenError, LDAPExceptionError

class LDAPAuthenticationBackend:
    """
    Django authentication backend using ldap3 to authenticate against Active Directory
    """

    def authenticate(self, request, username=None, password=None):
        if not username or not password:
            return None

        try:
            # 1️⃣ Connect to LDAP server
            server = Server(settings.LDAP_SERVER, get_info=ALL)

            # 2️⃣ Bind with service account
            bind_conn = Connection(
                server,
                user=settings.LDAP_BIND_DN,
                password=settings.LDAP_BIND_PASSWORD,
                auto_bind=True
            )

            # 3️⃣ Search for user
            search_filter = f"({settings.LDAP_USERNAME_FIELD}={username})"
            bind_conn.search(
                search_base=settings.LDAP_USER_SEARCH_BASE,
                search_filter=search_filter,
                search_scope=SUBTREE,
                attributes=list(settings.LDAP_USER_ATTR_MAP.values())
            )

            if not bind_conn.entries:
                print("❌ User not found in LDAP")
                return None

            user_entry = bind_conn.entries[0]
            user_dn = user_entry.entry_dn

            # 4️⃣ Bind as user to verify password
            user_conn = Connection(server, user=user_dn, password=password, auto_bind=True)
            if not user_conn.bound:
                print("❌ Invalid credentials")
                return None

            # 5️⃣ Create or update Django user
            user, _ = User.objects.get_or_create(username=username)

            for dj_field, ldap_attr in settings.LDAP_USER_ATTR_MAP.items():
                # Make sure attribute exists in LDAP entry
                value = getattr(user_entry, ldap_attr, None)
                setattr(user, dj_field, value.value if value else "")

            user.set_unusable_password()
            user.save()

            return user

        except (LDAPBindError, LDAPSocketOpenError, LDAPExceptionError) as e:
            print("LDAP ERROR:", e)
            return None
        except Exception as e:
            print("Unexpected error:", e)
            return None

    def get_user(self, user_id):
        try:
            return User.objects.get(pk=user_id)
        except User.DoesNotExist:
            return None