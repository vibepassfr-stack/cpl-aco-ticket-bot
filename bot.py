import discord
from discord.ext import commands
import os
import asyncio
import re

TOKEN = os.environ.get("DISCORD_TOKEN")
TICKET_CATEGORY_NAME = "🎫 TICKET ACO"
MEMBER_ROLE_NAME = "Membre"
ROLE_EMOJI = "🛒"
PAS_PRICE = "10€"
PAS_AMOUNT = 10
PAYPAL_EMAIL = "pierrelouisclemenson@gmail.com"
CART_ALL_CHANNEL_ID = 1584963621547413545

intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.reactions = True
bot = commands.Bot(command_prefix="!", intents=intents)

URL_REGEX = re.compile(r'https?://\S+')
EXPIRE_REGEX = re.compile(r'dans\s+(\d+)\s*(minutes?|min|secondes?|sec|heures?|h)', re.IGNORECASE)

claim_tracker = {}


def extract_links(text):
    return URL_REGEX.findall(text)


def parse_expire_seconds(text):
    match = EXPIRE_REGEX.search(text)
    if not match:
        return None
    value = int(match.group(1))
    unit = match.group(2).lower()
    if unit.startswith("h"):
        return value * 3600
    elif unit.startswith("s"):
        return value
    else:
        return value * 60


async def auto_delete(msg, seconds):
    await asyncio.sleep(seconds)
    try:
        await msg.delete()
    except Exception:
        pass


class TicketButton(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="📩 Ouvrir un ticket", style=discord.ButtonStyle.green, custom_id="open_ticket")
    async def open_ticket(self, interaction, button):
        guild = interaction.guild
        for ch in guild.text_channels:
            if ch.name == f"ticket-{interaction.user.name.lower().replace(' ', '-')}":
                await interaction.response.send_message(f"❌ Tu as déjà un ticket ouvert : {ch.mention}", ephemeral=True)
                return
        cat = discord.utils.get(guild.categories, name=TICKET_CATEGORY_NAME)
        if not cat:
            cat = await guild.create_category(TICKET_CATEGORY_NAME)
        ow = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            interaction.user: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True, attach_files=True, embed_links=True),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True, manage_channels=True),
        }
        ar = discord.utils.get(guild.roles, name="ADMIN")
        if ar:
            ow[ar] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True, manage_channels=True)
        tc = await cat.create_text_channel(name=f"ticket-{interaction.user.name.lower()}", overwrites=ow)
        e = discord.Embed(title="🎟️ Ticket ouvert", description=f"Bienvenue {interaction.user.mention} !\n\nDécris ta demande ici.\n\n🔒 pour fermer.", color=discord.Color.green())
        e.set_footer(text="CPL ACO")
        await tc.send(embed=e, view=CloseTicketButton())
        await interaction.response.send_message(f"✅ Ticket créé : {tc.mention}", ephemeral=True)


class CloseTicketButton(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="🔒 Fermer le ticket", style=discord.ButtonStyle.red, custom_id="close_ticket")
    async def close_ticket(self, interaction, button):
        e = discord.Embed(title="🔒 Ticket fermé", description=f"Fermé par {interaction.user.mention}.\nSuppression dans 5s.", color=discord.Color.red())
        await interaction.response.send_message(embed=e)
        await asyncio.sleep(5)
        await interaction.channel.delete()


class ClaimCartButton(discord.ui.View):
    def __init__(self, cart_data="", cart_links=None, ticket_qty=1):
        super().__init__(timeout=None)
        self.cart_data = cart_data
        self.cart_links = cart_links or []
        self.ticket_qty = ticket_qty

    @discord.ui.button(label="🛒 Claim Cart", style=discord.ButtonStyle.green, custom_id="claim_cart")
    async def claim_cart(self, interaction, button):
        guild = interaction.guild
        cat = discord.utils.get(guild.categories, name=TICKET_CATEGORY_NAME)
        if not cat:
            cat = await guild.create_category(TICKET_CATEGORY_NAME)
        claim_name = f"claim-{interaction.user.name.lower().replace(' ', '-')}"
        existing = None
        for ch in guild.text_channels:
            if ch.name == claim_name:
                existing = ch
                break
        lt = "\n".join(self.cart_links) if self.cart_links else "Aucun lien"
        tp = PAS_AMOUNT * self.ticket_qty
        uid = interaction.user.id
        if uid not in claim_tracker:
            claim_tracker[uid] = {"tickets": 0, "total_pas": 0}
        claim_tracker[uid]["tickets"] += self.ticket_qty
        claim_tracker[uid]["total_pas"] += tp
        claim_num = claim_tracker[uid]["tickets"] // self.ticket_qty
        if existing:
            e = discord.Embed(title=f"🛒 Nouveau Cart #{claim_num}", color=discord.Color.orange())
            e.add_field(name="📦 Détails", value=self.cart_data or "N/A", inline=False)
            e.add_field(name="🔗 Lien du panier", value=lt, inline=False)
            e.add_field(name="💰 PAS pour ce panier", value=f"**{PAS_PRICE} x {self.ticket_qty} = {tp}€**", inline=False)
            e.add_field(name="💶 Total cumulé", value=f"**{claim_tracker[uid]['total_pas']}€** ({claim_tracker[uid]['tickets']} tickets au total)", inline=False)
            e.add_field(name="💳 Paiement", value=f"📧 `{PAYPAL_EMAIL}`", inline=False)
            e.set_footer(text="CPL ACO - Claim System")
            await existing.send(embed=e)
            button.disabled = True
            button.label = f"✅ Claimed par {interaction.user.name}"
            button.style = discord.ButtonStyle.gray
            await interaction.message.edit(view=self)
            await interaction.response.send_message(f"✅ Cart ajouté à ton claim : {existing.mention}", ephemeral=True)
        else:
            ow = {
                guild.default_role: discord.PermissionOverwrite(view_channel=False),
                interaction.user: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True, attach_files=True, embed_links=True),
                guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True, manage_channels=True),
            }
            ar = discord.utils.get(guild.roles, name="ADMIN")
            if ar:
                ow[ar] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True, manage_channels=True)
            cc = await cat.create_text_channel(name=claim_name, overwrites=ow)
            welc = discord.Embed(title="🛒 Tes Claims - CPL ACO", description=f"Bienvenue {interaction.user.mention} !\n\nTous tes paniers claimés apparaîtront ici.\nChaque claim s'ajoute avec le PAS correspondant.\n\n💳 PayPal : `{PAYPAL_EMAIL}`\n⚠️ **Pas de paiement = pas de billets.**", color=discord.Color.blue())
            welc.set_footer(text="CPL ACO - Claim System")
            await cc.send(embed=welc, view=CloseTicketButton())
            e = discord.Embed(title=f"🛒 Cart #{claim_num}", color=discord.Color.gold())
            e.add_field(name="📦 Détails", value=self.cart_data or "N/A", inline=False)
            e.add_field(name="🔗 Lien du panier", value=lt, inline=False)
            e.add_field(name="💰 PAS pour ce panier", value=f"**{PAS_PRICE} x {self.ticket_qty} = {tp}€**", inline=False)
            e.add_field(name="💶 Total cumulé", value=f"**{claim_tracker[uid]['total_pas']}€** ({claim_tracker[uid]['tickets']} tickets au total)", inline=False)
            e.add_field(name="💳 Paiement", value=f"📧 `{PAYPAL_EMAIL}`", inline=False)
            e.set_footer(text="CPL ACO - Claim System")
            await cc.send(embed=e)
            button.disabled = True
            button.label = f"✅ Claimed par {interaction.user.name}"
            button.style = discord.ButtonStyle.gray
            await interaction.message.edit(view=self)
            await interaction.response.send_message(f"✅ Claim ouvert : {cc.mention}", ephemeral=True)


@bot.event
async def on_ready():
    bot.add_view(TicketButton())
    bot.add_view(CloseTicketButton())
    bot.add_view(ClaimCartButton())
    print(f"Bot connecté en tant que {bot.user}")


@bot.event
async def on_message(message):
    if message.author == bot.user:
        return
    if message.channel.id == CART_ALL_CHANNEL_ID and (message.webhook_id or message.author.bot):
        oc = message.content or ""
        al = extract_links(oc)
        en = ""
        ve = ""
        da = ""
        ca = ""
        pr = ""
        qt = ""
        qi = 1
        ti = ""
        es = None
        et = ""
        ft = oc
        for emb in message.embeds:
            if emb.title:
                en = emb.title
            for field in emb.fields:
                fn = field.name.lower().strip()
                fv = str(field.value)
                ft += " " + fv
                if fn == "event":
                    en = fv
                elif fn == "venue":
                    ve = fv
                elif fn == "date":
                    da = fv
                elif "catégorie" in fn or "categorie" in fn:
                    ca = fv
                elif fn == "prix" or fn == "price":
                    pr = fv
                elif "quantité" in fn or "quantite" in fn or fn == "qty":
                    qt = fv
                    try:
                        qi = int(re.search(r'\d+', fv).group())
                    except Exception:
                        qi = 1
                elif fn == "tickets":
                    ti = fv
                elif "lien" in fn:
                    al.extend(extract_links(fv))
                elif "expire" in fn:
                    et = fv
            if emb.description:
                al.extend(extract_links(emb.description))
                ft += " " + emb.description
        es = parse_expire_seconds(et) if et else parse_expire_seconds(ft)
        try:
            await message.delete()
        except Exception:
            pass
        tp = PAS_AMOUNT * qi
        e = discord.Embed(color=0x2ecc71)
        e.title = f"🎫 {en}" if en else "🎫 Nouveau Panier"
        dl = []
        if da:
            dl.append(f"📅 **Date :** {da}")
        if ve:
            dl.append(f"📍 **Lieu :** {ve}")
        if ca:
            dl.append(f"🏷️ **Catégorie :** {ca}")
        if pr:
            dl.append(f"💶 **Prix du billet :** {pr}")
        if qt:
            dl.append(f"🔢 **Quantité :** {qt}")
        if ti:
            dl.append(f"🎟️ **Places :** {ti}")
        if es:
            mn = es // 60
            dl.append(f"⏳ **Expire dans :** {mn} min" if mn > 0 else f"⏳ **Expire dans :** {es} sec")
        dl.append("")
        dl.append("━━━━━━━━━━━━━━━━━━━━")
        dl.append(f"💰 **PAS : {PAS_PRICE} par ticket = {tp}€ total**")
        dl.append("*(prix par billet, pas pour le lot)*")
        dl.append("")
        dl.append("⚠️ **En cliquant sur Claim Cart, tu t'engages à payer le PAS pour chaque billet.**")
        e.description = "\n".join(dl)
        e.set_footer(text="CPL ACO")
        cd = "\n".join([l for l in dl if l.strip() and "━" not in l])
        view = ClaimCartButton(cart_data=cd, cart_links=al, ticket_qty=qi)
        bm = await message.channel.send(embed=e, view=view)
        if es and es > 0:
            asyncio.create_task(auto_delete(bm, es))
        return
    await bot.process_commands(message)


@bot.command(name="ticket")
@commands.has_permissions(administrator=True)
async def setup_ticket(ctx):
    e = discord.Embed(title="🎫 Tickets - CPL ACO", description="Clique pour ouvrir un ticket privé.", color=discord.Color.blue())
    e.set_footer(text="CPL ACO")
    await ctx.message.delete()
    await ctx.send(embed=e, view=TicketButton())


@bot.command(name="roles")
@commands.has_permissions(administrator=True)
async def setup_roles(ctx):
    e = discord.Embed(title="👑 Sélection des rôles", description=f"{ROLE_EMOJI} — **CART**\n\nClique pour obtenir le rôle", color=discord.Color.purple())
    e.set_footer(text="CPL ACO")
    await ctx.message.delete()
    msg = await ctx.send(embed=e)
    await msg.add_reaction(ROLE_EMOJI)


@bot.command(name="setpas")
@commands.has_permissions(administrator=True)
async def set_pas(ctx, *, price: str):
    global PAS_PRICE, PAS_AMOUNT
    PAS_PRICE = price
    try:
        PAS_AMOUNT = int(re.search(r'\d+', price).group())
    except Exception:
        PAS_AMOUNT = 10
    await ctx.send(f"✅ PAS mis à jour : **{PAS_PRICE}** par ticket")


@bot.command(name="facture")
@commands.has_permissions(administrator=True)
async def facture(ctx, member: discord.Member = None):
    if member:
        uid = member.id
        if uid not in claim_tracker or claim_tracker[uid]["tickets"] == 0:
            await ctx.send(f"❌ {member.mention} n'a aucun claim.")
            return
        d = claim_tracker[uid]
        e = discord.Embed(title="💳 Facture PAS - CPL ACO", color=discord.Color.blue())
        e.add_field(name="👤 Membre", value=member.mention, inline=False)
        e.add_field(name="🎟️ Tickets claimés", value=f"**{d['tickets']}** ticket(s)", inline=True)
        e.add_field(name="💰 PAS unitaire", value=f"**{PAS_PRICE}**", inline=True)
        e.add_field(name="💶 Total à payer", value=f"**{d['total_pas']}€**", inline=False)
        e.add_field(name="💳 PayPal", value=f"📧 `{PAYPAL_EMAIL}`", inline=False)
        e.add_field(name="⚠️", value="**Pas de paiement = pas de billets.**", inline=False)
        e.set_footer(text="CPL ACO")
        await ctx.send(embed=e)
    else:
        if not claim_tracker:
            await ctx.send("❌ Aucun claim enregistré.")
            return
        e = discord.Embed(title="📊 Résumé des claims", color=discord.Color.blue())
        for uid, d in claim_tracker.items():
            m = ctx.guild.get_member(uid)
            n = m.mention if m else f"<@{uid}>"
            e.add_field(name=n, value=f"🎟️ {d['tickets']} ticket(s) | 💶 {d['total_pas']}€", inline=False)
        e.set_footer(text=f"PayPal : {PAYPAL_EMAIL}")
        await ctx.send(embed=e)


@bot.command(name="resetclaims")
@commands.has_permissions(administrator=True)
async def reset_claims(ctx, member: discord.Member = None):
    global claim_tracker
    if member:
        if member.id in claim_tracker:
            del claim_tracker[member.id]
            await ctx.send(f"✅ Claims de {member.mention} remis à zéro.")
        else:
            await ctx.send(f"❌ {member.mention} n'a aucun claim.")
    else:
        claim_tracker = {}
        await ctx.send("✅ Tous les claims remis à zéro.")


@bot.event
async def on_raw_reaction_add(payload):
    if payload.member.bot:
        return
    if str(payload.emoji) == ROLE_EMOJI:
        g = bot.get_guild(payload.guild_id)
        r = discord.utils.get(g.roles, name=MEMBER_ROLE_NAME)
        if r:
            await payload.member.add_roles(r)


@bot.event
async def on_raw_reaction_remove(payload):
    g = bot.get_guild(payload.guild_id)
    m = await g.fetch_member(payload.user_id)
    if m.bot:
        return
    if str(payload.emoji) == ROLE_EMOJI:
        r = discord.utils.get(g.roles, name=MEMBER_ROLE_NAME)
        if r:
            await m.remove_roles(r)


bot.run(TOKEN)
