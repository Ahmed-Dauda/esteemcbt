from import_export import resources, fields
from import_export.widgets import ForeignKeyWidget, DateWidget
from django.contrib.auth import get_user_model
import re
from datetime import datetime as _dt, date as _date, timedelta
from .models import FinanceRecord, Session, Term
from quiz.models import School

User = get_user_model()


# ----------------------------------------------------------------------
# Widget that scopes the lookup by the row's "school" value
# ----------------------------------------------------------------------

from import_export import resources, fields
from import_export.widgets import ForeignKeyWidget, DateWidget
from django.contrib.auth import get_user_model
from .models import FinanceRecord
from sms.models import Session, Term
from student.models import School   # or wherever your School model lives


User = get_user_model()


import logging
from import_export import resources, fields
from import_export.widgets import ForeignKeyWidget, DateWidget
from django.contrib.auth import get_user_model

from .models import FinanceRecord
from sms.models import Session, Term
from student.models import School   # adjust import path if needed

User = get_user_model()
logger = logging.getLogger('finance.import')

import logging
from import_export import resources, fields
from import_export.widgets import ForeignKeyWidget, DateWidget
from django.contrib.auth import get_user_model

from .models import FinanceRecord
from sms.models import Session, Term
from student.models import School   # adjust import path if needed

User = get_user_model()
logger = logging.getLogger('finance.import')

# --- ADD IT HERE ---
MAX_DATE_DRIFT_DAYS = 120   # a week_start further than this from today is rejected
# -------------------

# ------------------------------------------------------------------
# Widgets
# ------------------------------------------------------------------
class SchoolScopedFKWidget(ForeignKeyWidget):
    """FK widget scoped to the row's school, whitespace/case tolerant."""
    def get_queryset(self, value, row, *args, **kwargs):
        qs = super().get_queryset(value, row, *args, **kwargs)
        school_name = (row.get('school') or '').strip()
        if school_name:
            qs = qs.filter(school__school_name__iexact=school_name)
        return qs

    def clean(self, value, row=None, *args, **kwargs):
        if value is None or value == '':
            return None
        value = str(value).strip()
        qs = self.get_queryset(value, row, *args, **kwargs)

        obj = qs.filter(**{self.field: value}).first()
        if obj is None:
            obj = qs.filter(**{f"{self.field}__iexact": value}).first()
        if obj is None:
            raise ValueError(
                f"No {self.model.__name__} with {self.field}={value!r} "
                f"for school {row.get('school')!r}."
            )
        return obj


class ScopedAutoCreateUserWidget(ForeignKeyWidget):
    """
    Accountant-provided username from the file.
      - exists under this school        -> use it
      - doesn't exist anywhere          -> create under this school
      - exists under a DIFFERENT school -> reject with clear error
    """
    def clean(self, value, row=None, **kwargs):
        if not value or not str(value).strip():
            return None
        username = str(value).strip()

        request = kwargs.get('request')
        school = getattr(request.user, 'school', None) if request else None
        if school is None:
            raise ValueError(f"Cannot resolve {username!r}: importer has no school.")

        # 1. Exists under THIS school? Use it (re-import case)
        obj = (
            User.objects.filter(school=school, username=username).first()
            or User.objects.filter(school=school, username__iexact=username).first()
        )
        if obj is not None:
            return obj

        # 2. Exists globally under a DIFFERENT school? Reject.
        conflict = User.objects.filter(username__iexact=username).first()
        if conflict is not None:
            raise ValueError(
                f"Username {username!r} already exists under "
                f"{conflict.school!r}. Please choose a different username."
            )

        # 3. Create it under this school
        names = (row.get('names') or '').strip()
        parts = names.split(None, 1)
        first_name = parts[0] if parts else ''
        last_name  = parts[1] if len(parts) > 1 else ''

        slug = ''.join(c for c in school.school_name.lower() if c.isalnum()) or 'school'
        email = f"{username.lower()}@{slug}.local"
        if User.objects.filter(email=email).exists():
            email = f"{username.lower()}+{school.id}@{slug}.local"

        new_user = User.objects.create(
            username=username,
            email=email,
            first_name=first_name,
            last_name=last_name,
            student_class=row.get('student_class') or 'NA',
            school=school,
            is_active=False,
        )
        logger.info("Auto-created user %r under school %r", username, school)
        return new_user


class FlexibleDateWidget(DateWidget):
    """Day-first dates. Accepts Excel dates, Excel serial numbers, 2026-11-09,
    9/11/2026, 9-Nov-2026, 9 November 2026, with trailing text ignored."""
    FORMATS = ('%Y-%m-%d', '%Y/%m/%d', '%d/%m/%Y', '%d-%m-%Y', '%d.%m.%Y',
               '%d/%m/%y', '%d-%m-%y',
               '%d %b %Y', '%d %B %Y', '%d-%b-%Y', '%d-%B-%Y', '%d/%b/%Y')
    
    
    def clean(self, value, row=None, **kwargs):
        if value in (None, ''):
            return None
        if isinstance(value, _dt):
            return value.date()
        if isinstance(value, _date):
            return value

        # Excel serial number (a date stored as 46335, or "46335.0")
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            serial = value
        else:
            text0 = str(value).replace('\xa0', ' ').strip()
            serial = float(text0) if re.fullmatch(r'\d{5}(\.0+)?', text0) else None
        if serial is not None and 30000 < serial < 80000:
            return (_dt(1899, 12, 30) + timedelta(days=int(serial))).date()

        text = str(value).replace('\xa0', ' ').strip()
        m = re.match(
            r'^(\d{1,4}[/\-.]\d{1,2}[/\-.]\d{1,4}'
            r'|\d{1,2}[ \-/][A-Za-z]{3,9}[ \-/]\d{4})', text)
        if m:
            text = m.group(1)
        for fmt in self.FORMATS:
            try:
                return _dt.strptime(text, fmt).date()
            except ValueError:
                continue
        raise ValueError(
            f"Cannot read the date {value!r}. Use 9-Nov-2026, 09/11/2026 or 2026-11-09 (day first).")



from django.db.models import F as _F

def rebuild_chain(student_id, session_id):
    """Recompute BBF, totals and status for one student's session, oldest row first.
    The first row keeps its stored opening balance; every later row opens at the previous balance."""
    running = None
    rows = (FinanceRecord.objects
            .filter(student_id=student_id, session_id=session_id)
            .order_by('term__order', _F('week_start').asc(nulls_first=True), 'sn'))
    for r in rows:
        bbf = r._d(r.balance_brought_forward) if running is None else running
        expense = r.compute_expense()
        total = r._d(r.initial_total_deposit) + bbf
        bal = total - expense
        FinanceRecord.objects.filter(pk=r.pk).update(
            total_expense=expense, balance_brought_forward=bbf, total_deposit=total,
            current_balance=bal, status='exhausted' if bal <= 0 else 'remaining')
        running = bal

def _col(dataset, *names):
    """Index of the first header matching any of names (case/space-insensitive), else None."""
    for i, h in enumerate(dataset.headers or []):
        if str(h).strip().lower() in names:
            return i
    return None
# ------------------------------------------------------------------
# Resource
# ------------------------------------------------------------------
class FinanceRecordResource(resources.ModelResource):
    student = fields.Field(
        column_name='username',
        attribute='student',
        widget=ScopedAutoCreateUserWidget(User, field='username'),
    )
    school = fields.Field(
        column_name='school',
        attribute='school',
        widget=ForeignKeyWidget(School, field='school_name'),
    )
    session = fields.Field(
        column_name='session',
        attribute='session',
        widget=SchoolScopedFKWidget(Session, field='name'),
    )
    term = fields.Field(
        column_name='term',
        attribute='term',
        widget=SchoolScopedFKWidget(Term, field='name'),
    )
    week_start = fields.Field(
        column_name='week_start',
        attribute='week_start',
        widget=FlexibleDateWidget(),
    )

    class Meta:
        model = FinanceRecord
        fields = (
            'student',              # exported as "username"
            'names',
            'student_class',
            'school',
            'session',
            'term',
            'week_start',
            'initial_total_deposit',
            'school_shop',
            'caps',
            'haircut',
            'others',
            'note',
            'total_deposit',
            'total_expense',
            'balance_brought_forward',
            'current_balance',
            'status',
            'sn',                   # hidden identity — last column
        )
        export_order = fields
        import_id_fields = ('sn',)  # match by sn when present
        skip_unchanged = True
        report_skipped = False

    
    # ------------------------------------------------------------------
    def before_import(self, dataset, using_transactions, dry_run, **kwargs):
        idx = _col(dataset, 'week_start', 'week')
        if idx is not None:
            fixed = normalize_week_column(dataset.get_col(idx))
            del dataset[dataset.headers[idx]]
            dataset.append_col(fixed, header='week_start')

        FinanceRecord._skip_cascade = True      # last, so a rejected file never leaves it on

    def after_import(self, dataset, result, using_transactions, dry_run, **kwargs):
        FinanceRecord._skip_cascade = False
        if dry_run:
            return
        u_idx = _col(dataset, 'username', 'student')
        if u_idx is None:
            return
        users = {str(v).strip() for v in dataset.get_col(u_idx) if v}
        qs = FinanceRecord.objects.filter(student__username__in=users)

        s_idx = _col(dataset, 'session')
        if s_idx is not None:
            sessions = {str(v).strip() for v in dataset.get_col(s_idx) if v}
            qs = qs.filter(session__name__in=sessions)

        # usernames are not unique in NewUser, so limit the rebuild to the importer's school
        request = kwargs.get('request')
        school = getattr(getattr(request, 'user', None), 'school', None)
        if school:
            qs = qs.filter(school=school)

        for sid, ses in qs.values_list('student_id', 'session_id').distinct():
            rebuild_chain(sid, ses)

    def import_data(self, *args, **kwargs):
        try:
            return super().import_data(*args, **kwargs)
        finally:
            FinanceRecord._skip_cascade = False   # never stays on after a failed import

    # ------------------------------------------------------------------
    def before_import_row(self, row, **kwargs):
        from datetime import datetime as _dt, date as _date

        # ---- Normalize header keys IN PLACE (do NOT rebind row) ----
        for k in list(row.keys()):
            cleaned = str(k).strip().lower()
            if k != cleaned:
                row[cleaned] = row.pop(k)

        # ---- Alias common header variants to the model's field names ----
        aliases = {
            # BBF variants
            'bbf':                 'balance_brought_forward',
            'b_b_f':               'balance_brought_forward',
            'balance_b_f':         'balance_brought_forward',
            'balance_b/f':         'balance_brought_forward',
            'balance_bf':          'balance_brought_forward',
            'previous_balance':    'balance_brought_forward',
            'prev_balance':        'balance_brought_forward',
            'opening_balance':     'balance_brought_forward',
            'brought_forward':     'balance_brought_forward',
            'balance_c_f':         'balance_brought_forward',
            # Deposit variants
            'deposit':             'initial_total_deposit',
            'new_deposit':         'initial_total_deposit',
            'deposit_amount':      'initial_total_deposit',
            # Expense variants
            'shop':                'school_shop',
            'schoolshop':          'school_shop',
            'hair_cut':            'haircut',
            'other':               'others',
            'notes':               'note',
            # Student variants
            'student':             'username',
            'student_name':        'names',
            'class':               'student_class',
            'week':                'week_start',
        }
        for src, dest in aliases.items():
            if src in row and dest not in row:
                row[dest] = row.pop(src)

        row_number = kwargs.get('row_number', '?')

        # ---- Normalize sn ----
        sn_val = row.get('sn')
        if sn_val in (None, '', 'None'):
            row.pop('sn', None)
        else:
            try:
                row['sn'] = int(str(sn_val).strip())
            except (ValueError, TypeError):
                row.pop('sn', None)

        # ---- Multi-tenant guard: file's school must match importer's school ----
        request = kwargs.get('request')
        importer_school = getattr(request.user, 'school', None) if request else None

        file_school_name = (row.get('school') or '').strip()

        if importer_school and file_school_name:
            if file_school_name.lower() != importer_school.school_name.lower():
                raise ValueError(
                    f"Row {row_number}: The file says this record belongs to "
                    f"'{file_school_name}', but you are logged in as "
                    f"'{importer_school.school_name}'. "
                    f"Log in with the account for '{file_school_name}', or "
                    f"change the 'school' column in the file to match."
                )

        # Force importer's school (a no-op now that we've validated they match)
        if importer_school:
            row['school'] = importer_school.school_name

        # ---- Whitespace cleanup on text values ----
        for f in ('session', 'term', 'username', 'names', 'student_class'):
            if row.get(f):
                row[f] = str(row[f]).strip()

        # ---- Reject rows with no names AND no username ----
        names    = (row.get('names') or '').strip()
        username = (row.get('username') or '').strip()
        if not names and not username:
            raise ValueError(
                f"Row {row_number}: no 'names' and no 'username'. "
                f"Values: names={row.get('names')!r}, username={row.get('username')!r}"
            )

        # ---- Debug log: what keys did we actually receive? ----
        logger.info("Import row %s keys: %s", row_number, sorted(row.keys()))

        # ---- Natural-key fallback ----
        if not row.get('sn') and importer_school:
            week      = row.get('week_start')
            sess_name = (row.get('session') or '').strip()
            term_name = (row.get('term') or '').strip()

            if username and week and sess_name and term_name:
                student = (
                    User.objects.filter(school=importer_school, username=username).first()
                    or User.objects.filter(username=username).first()
                )
                session = (
                    Session.objects.filter(school=importer_school, name__iexact=sess_name).first()
                    or Session.objects.filter(name__iexact=sess_name).first()
                )
                term = (
                    Term.objects.filter(school=importer_school, name__iexact=term_name).first()
                    or Term.objects.filter(name__iexact=term_name).first()
                )

                # Normalize week_start to a date
                try:
                    week_dt = FlexibleDateWidget().clean(week)
                except ValueError:
                    week_dt = None

                logger.info(
                    "Fallback: user=%r week=%r(type %s) session=%r term=%r "
                    "| student=%s session=%s term=%s",
                    username, week, type(week).__name__, sess_name, term_name,
                    student, session, term,
                )

                if student and session and term and week_dt:
                    existing = FinanceRecord.objects.filter(
                        student=student,
                        week_start=week_dt,
                        session=session,
                        term=term,
                    ).first()
                    if existing:
                        row['sn'] = existing.sn
                        logger.info("Fallback MATCH sn=%s — updating", existing.sn)
                    else:
                        logger.info(
                            "Fallback: no match for student=%s week=%s session=%s term=%s",
                            student, week_dt, session, term,
                        )
                        

    # ------------------------------------------------------------------
    def before_save_instance(self, instance, using_transactions, dry_run):
        """
        Prepare a FinanceRecord for saving during an import.

        Runs BEFORE the model's save() is called (which will short-circuit
        to the fast path because _skip_cascade=True). So everything the
        record needs — names, student_class, balance_brought_forward,
        total_deposit, current_balance, status — must be computed here.
        """
        from decimal import Decimal

        # ------------------------------------------------------------------
        # 1. names — must never be None or empty (NOT NULL column)
        # ------------------------------------------------------------------
        if not instance.names:
            if instance.student:
                full = (
                    f"{instance.student.first_name or ''} "
                    f"{instance.student.last_name or ''}"
                ).strip()
                instance.names = (
                    full
                    or instance.student.username
                    or 'Unknown'
                )
            else:
                instance.names = 'Unknown'

        # ------------------------------------------------------------------
        # 2. student_class — fall back to the linked user's class
        # ------------------------------------------------------------------
        if not instance.student_class or instance.student_class == 'NA':
            if instance.student and instance.student.student_class:
                instance.student_class = instance.student.student_class
            else:
                instance.student_class = 'NA'

        # ------------------------------------------------------------------
        # 3. Safe Decimal coercion helper
        # ------------------------------------------------------------------
        def _d(v):
            if v in (None, '', 'None'):
                return Decimal('0')
            try:
                return Decimal(str(v))
            except Exception:
                return Decimal('0')

        deposit = _d(instance.initial_total_deposit)
        bbf     = _d(instance.balance_brought_forward)

        # ------------------------------------------------------------------
        # 4. Safety net: BBF typed into the current_balance column by mistake
        # ------------------------------------------------------------------
        provided_current = _d(instance.current_balance)
        if bbf == 0 and provided_current != 0:
            bbf = provided_current
            instance.balance_brought_forward = provided_current

        # ------------------------------------------------------------------
        # 5. Cascade BBF from the previous record when the file left it blank
        # ------------------------------------------------------------------
        #    (a) Same session, earlier week
        #    (b) If none, any earlier term within the same session
        #    (c) If none, the last record in any earlier session
        #    All scoped to the record's school so cross-tenant leakage
        #    can't happen.
        # ------------------------------------------------------------------
        if (
            bbf == 0
            and instance.student_id
            and instance.school_id
            and instance.session_id
            and instance.week_start
        ):
            prev = None

            # (a) Same session, earlier week (or same week, earlier sn)
            if instance.term_id:
                prev = (
                    FinanceRecord.objects
                    .filter(
                        school_id=instance.school_id,
                        student_id=instance.student_id,
                        session_id=instance.session_id,
                    )
                    .exclude(pk=instance.pk)
                    .filter(week_start__lt=instance.week_start)
                    .order_by('-week_start', '-sn')
                    .first()
                )

            # (b) Same session, any earlier term (week_start may be missing
            #     or out of order across terms)
            if prev is None and instance.term_id and hasattr(instance.term, 'order'):
                prev = (
                    FinanceRecord.objects
                    .filter(
                        school_id=instance.school_id,
                        student_id=instance.student_id,
                        session_id=instance.session_id,
                    )
                    .exclude(pk=instance.pk)
                    .filter(term__order__lt=instance.term.order)
                    .order_by('-term__order', '-week_start', '-sn')
                    .first()
                )

            # (c) Earlier session — carry forward the closing balance
            if prev is None:
                prev = (
                    FinanceRecord.objects
                    .filter(
                        school_id=instance.school_id,
                        student_id=instance.student_id,
                        session_id__lt=instance.session_id,
                    )
                    .exclude(pk=instance.pk)
                    .order_by('-session_id', '-term__order', '-week_start', '-sn')
                    .first()
                )

            if prev is not None:
                bbf = _d(prev.current_balance)
                instance.balance_brought_forward = bbf

        # ------------------------------------------------------------------
        # 6. Auto-compute derived fields
        # ------------------------------------------------------------------
        instance.total_deposit = deposit + bbf
        instance.total_expense = (
            _d(instance.school_shop)
            + _d(instance.caps)
            + _d(instance.haircut)
            + _d(instance.others)
        )
        instance.current_balance = instance.total_deposit - instance.total_expense
        instance.status          = 'exhausted' if instance.current_balance <= 0 else 'remaining'


def normalize_week_column(values):
    """Return the week_start column as 'YYYY/MM/DD' strings, or raise ValueError listing bad rows."""
    first_gt12 = second_gt12 = False
    for v in values:
        if isinstance(v, str):
            m = re.match(r'^\s*(\d{1,2})[/\-.](\d{1,2})[/\-.]\d{2,4}', v)
            if m:
                first_gt12 |= int(m.group(1)) > 12
                second_gt12 |= int(m.group(2)) > 12
    if first_gt12 and second_gt12:
        raise ValueError("The week_start column mixes day-first and month-first dates. "
                         "Use one format, for example 2026/11/25.")

    widget, out, problems = FlexibleDateWidget(), [], []
    today = _date.today()
    for i, v in enumerate(values, start=2):          # row 2 is the first data row
        if v in (None, ''):
            out.append(''); continue
        try:
            if second_gt12 and isinstance(v, str):    # month-first file: swap day and month
                v = re.sub(r'^\s*(\d{1,2})([/\-.])(\d{1,2})', r'\3\2\1', v)
            d = widget.clean(v)
        except ValueError as e:
            problems.append(f"Row {i}: {e}"); continue
            
        if abs((d - today).days) > MAX_DATE_DRIFT_DAYS:
            problems.append(f"Row {i}: {d:%d %b %Y} is more than {MAX_DATE_DRIFT_DAYS} days "
                            f"from today. Check that the day and month are not swapped.")
            continue
            
        # --- THIS IS THE LINE THAT FORCES THE FORMAT ---
        out.append(d.strftime('%Y/%m/%d')) 
        
    if problems:
        raise ValueError("; ".join(problems[:10]))
    return out
