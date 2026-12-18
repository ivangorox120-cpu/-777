.class public final Lorg/gusigame/welcome/Welcome;
.super Ljava/lang/Object;
.implements Landroid/content/DialogInterface$OnClickListener;

.field private final owner:@OWNER@
.field private final game:Landroid/content/Intent;
.field private dialog:Landroid/app/AlertDialog;
.field private waiting:Z
.field private done:Z

.method private constructor <init>(@OWNER@Landroid/content/Intent;)V
    .locals 0
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    iput-object p1, p0, Lorg/gusigame/welcome/Welcome;->owner:@OWNER@
    iput-object p2, p0, Lorg/gusigame/welcome/Welcome;->game:Landroid/content/Intent;
    return-void
.end method

.method public static show(@OWNER@Landroid/content/Intent;)V
    .locals 4
    invoke-virtual {p0}, Landroid/app/Activity;->isFinishing()Z
    move-result v0
    if-nez v0, :return
    invoke-virtual {p0}, Landroid/app/Activity;->isDestroyed()Z
    move-result v0
    if-nez v0, :return
    iget-object v0, p0, @OWNER@->gusiWelcome:Lorg/gusigame/welcome/Welcome;
    if-nez v0, :return
    new-instance v0, Lorg/gusigame/welcome/Welcome;
    invoke-direct {v0, p0, p1}, Lorg/gusigame/welcome/Welcome;-><init>(@OWNER@Landroid/content/Intent;)V
    iput-object v0, p0, @OWNER@->gusiWelcome:Lorg/gusigame/welcome/Welcome;
    :try_start
    new-instance v1, Landroid/app/AlertDialog$Builder;
    const/4 v2, 0x4
    invoke-direct {v1, p0, v2}, Landroid/app/AlertDialog$Builder;-><init>(Landroid/content/Context;I)V
    const-string v2, "Reflux Player · Hector6729"
    invoke-virtual {v1, v2}, Landroid/app/AlertDialog$Builder;->setTitle(Ljava/lang/CharSequence;)Landroid/app/AlertDialog$Builder;
    const-string v2, "ЭТОТ ПОРТ БЫЛ СДЕЛАН С ЛЮБОВЬЮ ОТ GusiGame"
    invoke-virtual {v1, v2}, Landroid/app/AlertDialog$Builder;->setMessage(Ljava/lang/CharSequence;)Landroid/app/AlertDialog$Builder;
    const/4 v3, 0x0
    invoke-virtual {v1, v3}, Landroid/app/AlertDialog$Builder;->setCancelable(Z)Landroid/app/AlertDialog$Builder;
    const-string v2, "Подписаться на канал"
    invoke-virtual {v1, v2, v0}, Landroid/app/AlertDialog$Builder;->setPositiveButton(Ljava/lang/CharSequence;Landroid/content/DialogInterface$OnClickListener;)Landroid/app/AlertDialog$Builder;
    const-string v2, "Пропустить"
    invoke-virtual {v1, v2, v0}, Landroid/app/AlertDialog$Builder;->setNegativeButton(Ljava/lang/CharSequence;Landroid/content/DialogInterface$OnClickListener;)Landroid/app/AlertDialog$Builder;
    invoke-virtual {v1}, Landroid/app/AlertDialog$Builder;->create()Landroid/app/AlertDialog;
    move-result-object v1
    iput-object v1, v0, Lorg/gusigame/welcome/Welcome;->dialog:Landroid/app/AlertDialog;
    invoke-virtual {v1, v3}, Landroid/app/Dialog;->setCanceledOnTouchOutside(Z)V
    invoke-virtual {v1}, Landroid/app/Dialog;->show()V
    :try_end
    .catch Ljava/lang/RuntimeException; {:try_start .. :try_end} :fallback
    :return
    return-void
    :fallback
    move-exception v1
    invoke-direct {v0}, Lorg/gusigame/welcome/Welcome;->proceed()V
    return-void
.end method

.method public onClick(Landroid/content/DialogInterface;I)V
    .locals 4
    iget-boolean v0, p0, Lorg/gusigame/welcome/Welcome;->done:Z
    if-nez v0, :end
    iget-boolean v0, p0, Lorg/gusigame/welcome/Welcome;->waiting:Z
    if-nez v0, :end
    invoke-interface {p1}, Landroid/content/DialogInterface;->dismiss()V
    const/4 v0, -0x1
    if-ne p2, v0, :skip
    :try_start
    iget-object v0, p0, Lorg/gusigame/welcome/Welcome;->owner:@OWNER@
    new-instance v1, Landroid/content/Intent;
    const-string v2, "android.intent.action.VIEW"
    const-string v3, "https://t.me/GusiGame_TG"
    invoke-static {v3}, Landroid/net/Uri;->parse(Ljava/lang/String;)Landroid/net/Uri;
    move-result-object v3
    invoke-direct {v1, v2, v3}, Landroid/content/Intent;-><init>(Ljava/lang/String;Landroid/net/Uri;)V
    const/4 v2, 0x1
    iput-boolean v2, p0, Lorg/gusigame/welcome/Welcome;->waiting:Z
    invoke-virtual {v0, v1}, Landroid/app/Activity;->startActivity(Landroid/content/Intent;)V
    :try_end
    .catch Ljava/lang/Exception; {:try_start .. :try_end} :unavailable
    :end
    return-void
    :unavailable
    move-exception v0
    :skip
    invoke-direct {p0}, Lorg/gusigame/welcome/Welcome;->proceed()V
    return-void
.end method

.method private proceed()V
    .locals 2
    iget-boolean v0, p0, Lorg/gusigame/welcome/Welcome;->done:Z
    if-nez v0, :end
    iget-object v0, p0, Lorg/gusigame/welcome/Welcome;->owner:@OWNER@
    invoke-virtual {v0}, Landroid/app/Activity;->isFinishing()Z
    move-result v1
    if-nez v1, :end
    invoke-virtual {v0}, Landroid/app/Activity;->isDestroyed()Z
    move-result v1
    if-nez v1, :end
    const/4 v1, 0x1
    iput-boolean v1, p0, Lorg/gusigame/welcome/Welcome;->done:Z
    iget-object v1, p0, Lorg/gusigame/welcome/Welcome;->game:Landroid/content/Intent;
    invoke-virtual {v0, v1}, Landroid/app/Activity;->startActivity(Landroid/content/Intent;)V
    invoke-virtual {v0}, Landroid/app/Activity;->finish()V
    const/4 v1, 0x0
    invoke-virtual {v0, v1, v1}, Landroid/app/Activity;->overridePendingTransition(II)V
    :end
    return-void
.end method

.method public resume()V
    .locals 1
    iget-boolean v0, p0, Lorg/gusigame/welcome/Welcome;->waiting:Z
    if-eqz v0, :end
    invoke-direct {p0}, Lorg/gusigame/welcome/Welcome;->proceed()V
    :end
    return-void
.end method

.method public dispose()V
    .locals 1
    iget-object v0, p0, Lorg/gusigame/welcome/Welcome;->dialog:Landroid/app/AlertDialog;
    if-eqz v0, :end
    invoke-virtual {v0}, Landroid/app/Dialog;->dismiss()V
    :end
    return-void
.end method

