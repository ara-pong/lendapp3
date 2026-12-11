# 備品貸出管理アプリ（第3回）

前回の授業でもらった備品貸出アプリのファイルを使って、カテゴリと貸出履歴の機能を追加しました。

## やったこと

### 1-1 カテゴリで備品を絞り込む

`views.py`

```
items = Equipment.objects.select_related("category")
categories = Category.objects.order_by("name", "pk")
category_id = request.GET.get("category")
selected_category = next(
    (category for category in categories if str(category.pk) == category_id),
    None,
)

if selected_category is not None:
    items = items.filter(category_id=selected_category.pk)
```

### 1-2 返却期限を過ぎた日付を赤字・太字にする

`list.html`

```
{% if loan and loan.due_date < today %}
  <strong style="color: red;">{{ loan.due_date|date:"Y/m/d" }}</strong>
{% else %}
  {{ loan.due_date|date:"Y/m/d"|default:"-" }}
{% endif %}
```

### 2-1 「自分の貸出」から返却する

`views.py`

```
def my_loan_return(request, pk):
    loan = get_object_or_404(Loan, pk=pk, borrower=request.user)
    item = get_object_or_404(Equipment.objects.select_for_update(), pk=loan.equipment_id)
    current_loan = item.current_loan
    if current_loan and current_loan.pk == loan.pk:
        _return_equipment(item, current_loan)
    return redirect("equipment:my_loans")
```

### 2-2 備品ごとの貸出履歴を見る

`views.py`

```
def equipment_history(request, pk):
    item = get_object_or_404(Equipment, pk=pk)
    loans = item.loans.all().select_related("borrower")
    return render(request, "equipment/equipment_history.html", {"item": item, "loans": loans})
```

### 3-1 カテゴリの登録・編集・削除画面を作る

`forms.py`

```
class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ["name"]
```

`views.py`

```
def category_create(request):
    if request.method == "POST":
        form = CategoryForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect("equipment:category_list")
```

### 3-2 貸出期間を3日・7日・14日から選ぶ

`list.html`

```
<select name="loan_days">
  <option value="3">3日</option>
  <option value="7" selected>7日</option>
  <option value="14">14日</option>
</select>
```

`views.py`

```
loan_days = request.POST.get("loan_days", "7")
if loan_days not in ("3", "7", "14"):
    return HttpResponseBadRequest("貸出期間は3日・7日・14日から選んでください。")
if item.status == "available" and item.current_loan is None:
    Loan.objects.create(
        equipment=item,
        borrower=request.user,
        due_date=timezone.localdate() + timedelta(days=int(loan_days)),
    )
```
