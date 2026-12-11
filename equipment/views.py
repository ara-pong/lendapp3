from datetime import timedelta

from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import HttpResponseBadRequest, HttpResponseForbidden, HttpResponseNotAllowed
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import CategoryForm, EquipmentForm
from .models import Category, Equipment, Loan


def equipment_list(request):
    items = Equipment.objects.select_related("category")
    categories = Category.objects.order_by("name", "pk")
    category_id = request.GET.get("category")
    selected_category = next(
        (category for category in categories if str(category.pk) == category_id),
        None,
    )

    if selected_category is not None:
        items = items.filter(category_id=selected_category.pk)

    return render(
        request,
        "equipment/list.html",
        {
            "items": items,
            "categories": categories,
            "selected_category": selected_category,
            "today": timezone.localdate(),
        },
    )


@login_required
def category_list(request):
    categories = Category.objects.order_by("name", "pk")
    return render(request, "equipment/category_list.html", {"categories": categories})


@login_required
def category_create(request):
    if request.method == "POST":
        form = CategoryForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect("equipment:category_list")
    else:
        form = CategoryForm()
    return render(request, "equipment/category_form.html", {"form": form, "title": "カテゴリの登録"})


@login_required
def category_update(request, pk):
    category = get_object_or_404(Category, pk=pk)
    if request.method == "POST":
        form = CategoryForm(request.POST, instance=category)
        if form.is_valid():
            form.save()
            return redirect("equipment:category_list")
    else:
        form = CategoryForm(instance=category)
    return render(request, "equipment/category_form.html", {"form": form, "title": "カテゴリの編集"})


@login_required
def category_delete(request, pk):
    category = get_object_or_404(Category, pk=pk)
    if request.method == "POST":
        category.delete()
        return redirect("equipment:category_list")
    if request.method == "GET":
        return render(request, "equipment/category_confirm_delete.html", {"category": category})
    return HttpResponseNotAllowed(["GET", "POST"])


@login_required
def equipment_create(request):
    if request.method == "POST":
        form = EquipmentForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect("equipment:list")
    else:
        form = EquipmentForm()
    return render(request, "equipment/form.html", {"form": form, "title": "備品の登録"})


@login_required
def equipment_update(request, pk):
    item = get_object_or_404(Equipment, pk=pk)
    if request.method == "POST":
        form = EquipmentForm(request.POST, instance=item)
        if form.is_valid():
            form.save()
            return redirect("equipment:list")
    else:
        form = EquipmentForm(instance=item)
    return render(request, "equipment/form.html", {"form": form, "title": "備品の編集"})


@login_required
def equipment_delete(request, pk):
    item = get_object_or_404(Equipment, pk=pk)
    if request.method == "POST":
        item.delete()
        return redirect("equipment:list")
    if request.method == "GET":
        return render(request, "equipment/confirm_delete.html", {"item": item})
    return HttpResponseNotAllowed(["GET", "POST"])


@login_required
@require_POST
@transaction.atomic
def equipment_lend(request, pk):
    item = get_object_or_404(Equipment.objects.select_for_update(), pk=pk)
    loan_days = request.POST.get("loan_days", "7")
    if loan_days not in ("3", "7", "14"):
        return HttpResponseBadRequest("貸出期間は3日・7日・14日から選んでください。")
    if item.status == "available" and item.current_loan is None:
        Loan.objects.create(
            equipment=item,
            borrower=request.user,
            due_date=timezone.localdate() + timedelta(days=int(loan_days)),
        )
        item.status = "lent"
        item.save(update_fields=["status"])
    return redirect("equipment:list")


def _return_equipment(item, loan):
    if loan:
        loan.returned_at = timezone.now()
        loan.save(update_fields=["returned_at"])
    item.status = "available"
    item.save(update_fields=["status"])


@login_required
@require_POST
@transaction.atomic
def equipment_return(request, pk):
    item = get_object_or_404(Equipment.objects.select_for_update(), pk=pk)
    loan = item.current_loan
    if loan and loan.borrower_id != request.user.pk:
        return HttpResponseForbidden()
    _return_equipment(item, loan)
    return redirect("equipment:list")


@login_required
def equipment_history(request, pk):
    item = get_object_or_404(Equipment, pk=pk)
    loans = item.loans.all().select_related("borrower")
    return render(request, "equipment/equipment_history.html", {"item": item, "loans": loans})


@login_required
def my_loans(request):
    loans = Loan.objects.filter(borrower=request.user).select_related("equipment")
    return render(request, "equipment/my_loans.html", {"loans": loans})


@login_required
@require_POST
@transaction.atomic
def my_loan_return(request, pk):
    loan = get_object_or_404(Loan, pk=pk, borrower=request.user)
    item = get_object_or_404(Equipment.objects.select_for_update(), pk=loan.equipment_id)
    current_loan = item.current_loan
    if current_loan and current_loan.pk == loan.pk:
        _return_equipment(item, current_loan)
    return redirect("equipment:my_loans")
