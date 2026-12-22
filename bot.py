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
CART_ALL_CHANNEL_ID = 1584963621547413545

intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.reactions = True
bot = commands.Bot(command_prefix="!", intents=intents)

URL_REGEX = re.compile(r'https?://\S+')
EXPIRE_REGEX = re.compile(r'dans\s+(\d+)\s*(minutes?|min|secondes?|sec|heures?|h)', re.IGNORECASE)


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
        for channel in guild.text_channels:
            if channel.name == f"ticket-{interaction.user.name.lower().replace(' ', '-')}":
                await interaction.response.send_message(f"❌ Tu as déjà un ticket ouvert : {channel.mention}", ephemeral=True)
                return
        category = discord.utils.get(guild.categories, name=TICKET_CATEGORY_NAME)
        if not category:
            category = await guild.create_category(TICKET_CATEGORY_NAME)
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            interaction.user: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True, attach_files=True, embed_links=True),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True, manage_channels=True),
        }
        admin_role = discord.utils.get(guild.roles, name="ADMIN")
        if admin_role:
            overwrites[admin_role] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True, manage_channels=True)
        ticket_channel = await category.create_text_channel(name=f"ticket-{interaction.user.name.lower()}", overwrites=overwrites)
        embed = discord.Embed(title="🎟️ Ticket ouvert", description=f"Bienvenue {interaction.user.mention} !\n\nDécris ta demande ici, un membre du staff te répondra.\n\nClique sur 🔒 pour fermer le ticket.", color=discord.Color.green())
        embed.set_footer(text="CPL ACO - Ticket System")
        await ticket_channel.send(embed=embed, view=CloseTicketButton())
        await interaction.response.send_message(f"✅ Ticket créé : {ticket_channel.mention}", ephemeral=True)


class CloseTicketButton(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="🔒 Fermer le ticket", style=discord.ButtonStyle.red, custom_id="close_ticket")
    async def close_ticket(self, interaction, button):
        embed = discord.Embed(title="🔒 Ticket fermé", description=f"Ticket fermé par {interaction.user.mention}.\nCe salon sera supprimé dans 5 secondes.", color=discord.Color.red())
        await interaction.response.send_message(embed=embed)
        await asyncio.sleep(5)
        await interaction.channel.delete()


class ClaimCartButton(discord.ui.View):
    def __init__(self, cart_data="", cart_links=None):
        super().__init__(timeout=None)
        self.cart_data = cart_data
        self.cart_links = cart_links or []

    @discord.ui.button(label="🛒 Claim Cart", style=discord.ButtonStyle.green, custom_id="claim_cart")
    async def claim_cart(self, interaction, button):
        guild = interaction.guild
        category = discord.utils.get(guild.categories, name=TICKET_CATEGORY_NAME)
        if not category:
            category = await guild.create_category(TICKET_CATEGORY_NAME)
        for channel in guild.text_channels:
            if channel.name == f"claim-{interaction.user.name.lower().replace(' ', '-')}":
                await interaction.response.send_message(f"❌ Tu as déjà un claim ouvert : {channel.mention}", ephemeral=True)
                return
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            interaction.user: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True, attach_files=True, embed_links=True),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True, manage_channels=True),
        }
        admin_role = discord.utils.get(guild.roles, name="ADMIN")
        if admin_role:
            overwrites[admin_role] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True, manage_channels=True)
        claim_channel = await category.create_text_channel(name=f"claim-{interaction.user.name.lower()}", overwrites=overwrites)
        links_text = "\n".join(self.cart_links) if self.cart_links else "Aucun lien"
        embed = discord.Embed(title="🛒 Cart Claim - CPL ACO", color=discord.Color.gold())
        embed.add_field(name="👤 Claim par", value=interaction.user.mention, inline=False)
        embed.add_field(name="📦 Détails du panier", value=self.cart_data or "N/A", inline=False)
        embed.add_field(name="🔗 Lien du panier", value=links_text, inline=False)
        embed.add_field(name="💰 PAS (commission)", value=f"**{PAS_PRICE} par ticket** (prix par billet, pas pour le lot)", inline=False)
        embed.add_field(name="📌 Infos", value="Un admin va te contacter pour finaliser le paiement du PAS et te transmettre les billets.", inline=False)
        embed.set_footer(text="CPL ACO - Claim System")
        await claim_channel.send(embed=embed, view=CloseTicketButton())
        button.disabled = True
        button.label = f"✅ Claimed par {interaction.user.name}"
        button.style = discord.ButtonStyle.gray
        await interaction.message.edit(view=self)
        await interaction.response.send_message(f"✅ Cart claim ouvert : {claim_channel.mention}", ephemeral=True)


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
        original_content = message.content or ""
        all_links = extract_links(original_content)
        event_name = ""
        venue = ""
        date = ""
        category = ""
        price = ""
        qty = ""
        tickets = ""
        expire_seconds = None
        expire_text = ""
        full_text = original_content
        for emb in message.embeds:
            if emb.title:
                event_name = emb.title
            for field in emb.fields:
                fn = field.name.lower().strip()
                fv = str(field.value)
                full_text += " " + fv
                if fn == "event":
                    event_name = fv
                elif fn == "venue":
                    venue = fv
                elif fn == "date":
                    date = fv
                elif "catégorie" in fn or "categorie" in fn:
                    category = fv
                elif fn == "prix" or fn == "price":
                    price = fv
                elif "quantité" in fn or "quantite" in fn or fn == "qty":
                    qty = fv
                elif fn == "tickets":
                    tickets = fv
                elif "lien" in fn:
                    all_links.extend(extract_links(fv))
                elif "expire" in fn:
                    expire_text = fv
            if emb.description:
                all_links.extend(extract_links(emb.description))
                full_text += " " + emb.description
        if not expire_text:
            expire_seconds = parse_expire_seconds(full_text)
        else:
            expire_seconds = parse_expire_seconds(expire_text)
        try:
            await message.delete()
        except Exception:
            pass
        embed = discord.Embed(color=0x2ecc71)
        if event_name:
            embed.title = f"🎫 {event_name}"
        else:
            embed.title = "🎫 Nouveau Panier"
        desc_lines = []
        if date:
            desc_lines.append(f"📅 **Date :** {date}")
        if venue:
            desc_lines.append(f"📍 **Lieu :** {venue}")
        if category:
            desc_lines.append(f"🏷️ **Catégorie :** {category}")
        if price:
            desc_lines.append(f"💶 **Prix du billet :** {price}")
        if qty:
            desc_lines.append(f"🔢 **Quantité :** {qty}")
        if tickets:
            desc_lines.append(f"🎟️ **Places :** {tickets}")
        if expire_seconds:
            mins = expire_seconds // 60
            if mins > 0:
                desc_lines.append(f"⏳ **Expire dans :** {mins} min")
            else:
                desc_lines.append(f"⏳ **Expire dans :** {expire_seconds} sec")
        desc_lines.append("")
        desc_lines.append(f"━━━━━━━━━━━━━━━━━━━━")
        desc_lines.append(f"💰 **PAS : {PAS_PRICE} par ticket**")
        desc_lines.append(f"*(prix par billet, pas pour le lot)*")
        desc_lines.append("")
        desc_lines.append("⚠️ **En cliquant sur Claim Cart, tu t'engages à payer le PAS pour chaque billet du panier.**")
        embed.description = "\n".join(desc_lines)
        embed.set_footer(text="CPL ACO")
        cart_data_str = "\n".join([l for l in desc_lines if l.strip() and "━" not in l])
        view = ClaimCartButton(cart_data=cart_data_str, cart_links=all_links)
        bot_msg = await message.channel.send(embed=embed, view=view)
        if expire_seconds and expire_seconds > 0:
            asyncio.create_task(auto_delete(bot_msg, expire_seconds))
        return
    await bot.process_commands(message)


@bot.command(name="ticket")
@commands.has_permissions(administrator=True)
async def setup_ticket(ctx):
    embed = discord.Embed(title="🎫 Système de Tickets - CPL ACO", description="Besoin d'aide ? Clique sur le bouton ci-dessous pour ouvrir un ticket privé.\n\nUn membre du staff te répondra dès que possible.", color=discord.Color.blue())
    embed.set_footer(text="CPL ACO")
    await ctx.message.delete()
    await ctx.send(embed=embed, view=TicketButton())


@bot.command(name="roles")
@commands.has_permissions(administrator=True)
async def setup_roles(ctx):
    embed = discord.Embed(title="👑 Sélection des rôles", description=f"Veuillez choisir votre rôle :\n\n{ROLE_EMOJI} — **CART**\n\nClique sur l'emoji pour obtenir le rôle • Reclique pour le retirer", color=discord.Color.purple())
    embed.set_footer(text="CPL ACO")
    await ctx.message.delete()
    msg = await ctx.send(embed=embed)
    await msg.add_reaction(ROLE_EMOJI)


@bot.command(name="setpas")
@commands.has_permissions(administrator=True)
async def set_pas(ctx, *, price: str):
    global PAS_PRICE
    PAS_PRICE = price
    await ctx.send(f"✅ PAS mis à jour : **{PAS_PRICE}** par ticket")


@bot.event
async def on_raw_reaction_add(payload):
    if payload.member.bot:
        return
    if str(payload.emoji) == ROLE_EMOJI:
        guild = bot.get_guild(payload.guild_id)
        role = discord.utils.get(guild.roles, name=MEMBER_ROLE_NAME)
        if role:
            await payload.member.add_roles(role)


@bot.event
async def on_raw_reaction_remove(payload):
    guild = bot.get_guild(payload.guild_id)
    member = await guild.fetch_member(payload.user_id)
    if member.bot:
        return
    if str(payload.emoji) == ROLE_EMOJI:
        role = discord.utils.get(guild.roles, name=MEMBER_ROLE_NAME)
        if role:
            await member.remove_roles(role)


bot.run(TOKEN)
