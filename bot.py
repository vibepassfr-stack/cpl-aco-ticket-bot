import discord
from discord.ext import commands
import os, asyncio, re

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
def extract_links(text): return URL_REGEX.findall(text)
def parse_expire_seconds(text):
    match = EXPIRE_REGEX.search(text)
    if not match: return None
    v = int(match.group(1))
    u = match.group(2).lower()
    if u.startswith("h"): return v*3600
    elif u.startswith("s"): return v
    else: return v*60
def check_contiguous(s):
    nums = [int(n) for n in re.findall(r'\d+', s)]
    if len(nums) < 2: return None
    nums.sort()
    for i in range(1, len(nums)):
        if nums[i] != nums[i-1]+1: return False
    return True
async def auto_delete(msg, sec):
    await asyncio.sleep(sec)
    try: await msg.delete()
    except: pass
class TicketButton(discord.ui.View):
    def __init__(self): super().__init__(timeout=None)
    @discord.ui.button(label="📩 Ouvrir un ticket", style=discord.ButtonStyle.green, custom_id="open_ticket")
    async def open_ticket(self, interaction, button):
        g = interaction.guild
        for c in g.text_channels:
            if c.name == f"ticket-{interaction.user.name.lower().replace(' ','-')}":
                return await interaction.response.send_message(f"❌ Ticket existant: {c.mention}", ephemeral=True)
        cat = discord.utils.get(g.categories, name=TICKET_CATEGORY_NAME) or await g.create_category(TICKET_CATEGORY_NAME)
        ow = {g.default_role: discord.PermissionOverwrite(view_channel=False), interaction.user: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True, attach_files=True, embed_links=True), g.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True, manage_channels=True)}
        ar = discord.utils.get(g.roles, name="ADMIN")
        if ar: ow[ar] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True, manage_channels=True)
        tc = await cat.create_text_channel(name=f"ticket-{interaction.user.name.lower()}", overwrites=ow)
        await tc.send(embed=discord.Embed(title="🎟️ Ticket ouvert", description=f"{interaction.user.mention}\nDécris ta demande. 🔒 pour fermer.", color=discord.Color.green()), view=CloseTicketButton())
        await interaction.response.send_message(f"✅ {tc.mention}", ephemeral=True)
class CloseTicketButton(discord.ui.View):
    def __init__(self): super().__init__(timeout=None)
    @discord.ui.button(label="🔒 Fermer", style=discord.ButtonStyle.red, custom_id="close_ticket")
    async def close_ticket(self, interaction, button):
        await interaction.response.send_message(embed=discord.Embed(title="🔒 Fermé", color=discord.Color.red()))
        await asyncio.sleep(5)
        await interaction.channel.delete()
class ClaimCartButton(discord.ui.View):
    def __init__(self, cd="", cl=None, tq=1):
        super().__init__(timeout=None)
        self.cd, self.cl, self.tq = cd, cl or [], tq
    @discord.ui.button(label="🛒 Claim Cart", style=discord.ButtonStyle.green, custom_id="claim_cart")
    async def claim_cart(self, interaction, button):
        g = interaction.guild
        cat = discord.utils.get(g.categories, name=TICKET_CATEGORY_NAME) or await g.create_category(TICKET_CATEGORY_NAME)
        cn = f"claim-{interaction.user.name.lower().replace(' ','-')}"
        ex = discord.utils.get(g.text_channels, name=cn)
        lt = "\n".join(self.cl) if self.cl else "Aucun lien"
        tp = PAS_AMOUNT * self.tq
        uid = interaction.user.id
        if uid not in claim_tracker: claim_tracker[uid] = {"tickets":0,"total_pas":0}
        claim_tracker[uid]["tickets"] += self.tq
        claim_tracker[uid]["total_pas"] += tp
        cn2 = claim_tracker[uid]["tickets"]//max(self.tq,1)
        if ex:
            e = discord.Embed(title=f"🛒 Cart #{cn2}", color=discord.Color.orange())
            e.add_field(name="📦", value=self.cd or "N/A", inline=False)
            e.add_field(name="🔗", value=lt, inline=False)
            e.add_field(name="💰 PAS", value=f"**{PAS_PRICE} x {self.tq} = {tp}€**", inline=False)
            e.add_field(name="💶 Total", value=f"**{claim_tracker[uid]['total_pas']}€** ({claim_tracker[uid]['tickets']} tickets)", inline=False)
            e.add_field(name="💳", value=f"`{PAYPAL_EMAIL}`", inline=False)
            await ex.send(embed=e)
        else:
            ow = {g.default_role: discord.PermissionOverwrite(view_channel=False), interaction.user: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True, attach_files=True, embed_links=True), g.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True, manage_channels=True)}
            ar = discord.utils.get(g.roles, name="ADMIN")
            if ar: ow[ar] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True, manage_channels=True)
            cc = await cat.create_text_channel(name=cn, overwrites=ow)
            await cc.send(embed=discord.Embed(title="🛒 Claims", description=f"{interaction.user.mention}\n💳 `{PAYPAL_EMAIL}`", color=discord.Color.blue()), view=CloseTicketButton())
            e = discord.Embed(title=f"🛒 Cart #{cn2}", color=discord.Color.gold())
            e.add_field(name="📦", value=self.cd or "N/A", inline=False)
            e.add_field(name="🔗", value=lt, inline=False)
            e.add_field(name="💰 PAS", value=f"**{PAS_PRICE} x {self.tq} = {tp}€**", inline=False)
            e.add_field(name="💶 Total", value=f"**{claim_tracker[uid]['total_pas']}€** ({claim_tracker[uid]['tickets']} tickets)", inline=False)
            e.add_field(name="💳", value=f"`{PAYPAL_EMAIL}`", inline=False)
            await cc.send(embed=e)
            ex = cc
        button.disabled = True
        button.label = f"✅ {interaction.user.name}"
        button.style = discord.ButtonStyle.gray
        await interaction.message.edit(view=self)
        await interaction.response.send_message(f"✅ {ex.mention}", ephemeral=True)
@bot.event
async def on_ready():
    bot.add_view(TicketButton())
    bot.add_view(CloseTicketButton())
    bot.add_view(ClaimCartButton())
    print(f"Bot: {bot.user}")
@bot.event
async def on_message(msg):
    if msg.author == bot.user: return
    if msg.channel.id == CART_ALL_CHANNEL_ID and (msg.webhook_id or msg.author.bot):
        oc = msg.content or ""
        al = extract_links(oc)
        en=ve=da=ca=pr=qt=ti=et=""
        qi=1
        ft=oc
        for emb in msg.embeds:
            if emb.title: en=emb.title
            for f in emb.fields:
                fn=f.name.lower().strip()
                fv=str(f.value)
                ft+=" "+fv
                if fn=="event": en=fv
                elif fn=="venue": ve=fv
                elif fn=="date": da=fv
                elif "catégorie" in fn or "categorie" in fn: ca=fv
                elif fn in("prix","price"): pr=fv
                elif "quantité" in fn or "quantite" in fn or fn=="qty":
                    qt=fv
                    try: qi=int(re.search(r'\d+',fv).group())
                    except: qi=1
                elif fn=="tickets": ti=fv
                elif "lien" in fn: al.extend(extract_links(fv))
                elif "expire" in fn: et=fv
            if emb.description:
                al.extend(extract_links(emb.description))
                ft+=" "+emb.description
        es=parse_expire_seconds(et) if et else parse_expire_seconds(ft)
        sc=check_contiguous(ti) if ti else None
        try: await msg.delete()
        except: pass
        tp=PAS_AMOUNT*qi
        e=discord.Embed(color=0x2ecc71)
        e.title=f"🎫 {en}" if en else "🎫 Nouveau Panier"
        dl=[]
        if da: dl.append(f"📅 **Date:** {da}")
        if ve: dl.append(f"📍 **Lieu:** {ve}")
        if ca: dl.append(f"🏷️ **Catégorie:** {ca}")
        if pr: dl.append(f"💶 **Prix/billet:** {pr}")
        if qt: dl.append(f"🔢 **Quantité:** {qt}")
        if ti:
            dl.append(f"🎟️ **Places:** {ti}")
            if sc is True: dl.append("✅ **Places contiguës**")
            elif sc is False: dl.append("⚠️ **Places NON contiguës !**")
        if es:
            mn=es//60
            dl.append(f"⏳ **Expire:** {mn}min" if mn>0 else f"⏳ {es}s")
        dl.append("")
        dl.append("━━━━━━━━━━━━━━━━━━━━")
        dl.append(f"💰 **PAS: {PAS_PRICE}/ticket = {tp}€**")
        dl.append("*(par billet, pas le lot)*")
        dl.append("")
        dl.append("⚠️ **Claim = engagement PAS**")
        e.description="\n".join(dl)
        e.set_footer(text="CPL ACO")
        cd="\n".join([l for l in dl if l.strip() and "━" not in l])
        v=ClaimCartButton(cd=cd, cl=al, tq=qi)
        bm=await msg.channel.send(embed=e, view=v)
        if es and es>0: asyncio.create_task(auto_delete(bm, es))
        return
    await bot.process_commands(msg)
@bot.command(name="ticket")
@commands.has_permissions(administrator=True)
async def setup_ticket(ctx):
    await ctx.message.delete()
    await ctx.send(embed=discord.Embed(title="🎫 Tickets", description="Clique pour un ticket.", color=discord.Color.blue()), view=TicketButton())
@bot.command(name="roles")
@commands.has_permissions(administrator=True)
async def setup_roles(ctx):
    await ctx.message.delete()
    m=await ctx.send(embed=discord.Embed(title="👑 Rôles", description=f"{ROLE_EMOJI} — CART", color=discord.Color.purple()))
    await m.add_reaction(ROLE_EMOJI)
@bot.command(name="setpas")
@commands.has_permissions(administrator=True)
async def set_pas(ctx, *, p: str):
    global PAS_PRICE, PAS_AMOUNT
    PAS_PRICE=p
    try: PAS_AMOUNT=int(re.search(r'\d+',p).group())
    except: PAS_AMOUNT=10
    await ctx.send(f"✅ PAS: **{PAS_PRICE}**/ticket")
@bot.command(name="facture")
@commands.has_permissions(administrator=True)
async def facture(ctx, member: discord.Member=None):
    if member:
        uid=member.id
        if uid not in claim_tracker or claim_tracker[uid]["tickets"]==0:
            return await ctx.send(f"❌ {member.mention} aucun claim.")
        d=claim_tracker[uid]
        e=discord.Embed(title="💳 Facture PAS", color=discord.Color.blue())
        e.add_field(name="👤", value=member.mention, inline=False)
        e.add_field(name="🎟️", value=f"**{d['tickets']}**", inline=True)
        e.add_field(name="💰", value=f"**{PAS_PRICE}**", inline=True)
        e.add_field(name="💶 Total", value=f"**{d['total_pas']}€**", inline=False)
        e.add_field(name="💳", value=f"`{PAYPAL_EMAIL}`", inline=False)
        await ctx.send(embed=e)
    else:
        if not claim_tracker: return await ctx.send("❌ Aucun claim.")
        e=discord.Embed(title="📊 Claims", color=discord.Color.blue())
        for uid,d in claim_tracker.items():
            m=ctx.guild.get_member(uid)
            e.add_field(name=m.mention if m else f"<@{uid}>", value=f"🎟️{d['tickets']} | 💶{d['total_pas']}€", inline=False)
        e.set_footer(text=f"PayPal: {PAYPAL_EMAIL}")
        await ctx.send(embed=e)
@bot.command(name="resetclaims")
@commands.has_permissions(administrator=True)
async def reset_claims(ctx, member: discord.Member=None):
    global claim_tracker
    if member:
        if member.id in claim_tracker: del claim_tracker[member.id]; await ctx.send(f"✅ Reset {member.mention}")
        else: await ctx.send("❌ Aucun.")
    else: claim_tracker={}; await ctx.send("✅ Reset all.")
@bot.event
async def on_raw_reaction_add(payload):
    if payload.member.bot: return
    if str(payload.emoji)==ROLE_EMOJI:
        g=bot.get_guild(payload.guild_id)
        r=discord.utils.get(g.roles, name=MEMBER_ROLE_NAME)
        if r: await payload.member.add_roles(r)
@bot.event
async def on_raw_reaction_remove(payload):
    g=bot.get_guild(payload.guild_id)
    m=await g.fetch_member(payload.user_id)
    if m.bot: return
    if str(payload.emoji)==ROLE_EMOJI:
        r=discord.utils.get(g.roles, name=MEMBER_ROLE_NAME)
        if r: await m.remove_roles(r)
bot.run(TOKEN)
